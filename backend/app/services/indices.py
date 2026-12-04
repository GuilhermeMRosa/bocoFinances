"""CDI e IPCA pela API pública do Banco Central (SGS)."""

import datetime as dt
from decimal import Decimal
from typing import Protocol

import httpx

URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados"
CDI_DAILY = 12  # % ao dia, só dias úteis
IPCA_MONTHLY = 433  # variação do mês em %, datada no dia 1

Series = list[tuple[dt.date, Decimal]]


class IndexUnavailable(Exception):
    pass


class IndexProvider(Protocol):
    def series(self, code: int, start: dt.date, end: dt.date) -> Series: ...


class BcbProvider:
    # a série só muda uma vez por dia: guarda enquanto o app estiver ligado
    _cache: dict[tuple[int, dt.date, dt.date], Series] = {}

    def __init__(self, transport: httpx.BaseTransport | None = None):
        self.transport = transport

    def series(self, code: int, start: dt.date, end: dt.date) -> Series:
        key = (code, start, end)
        if self.transport is None and key in self._cache:
            return self._cache[key]
        params = {
            "formato": "json",
            "dataInicial": f"{start:%d/%m/%Y}",
            "dataFinal": f"{end:%d/%m/%Y}",
        }
        try:
            with httpx.Client(timeout=15, transport=self.transport) as client:
                response = client.get(URL.format(code=code), params=params)
            if response.status_code == 404:  # nenhum valor publicado no período
                return []
            response.raise_for_status()
            result = [
                (dt.datetime.strptime(row["data"], "%d/%m/%Y").date(), Decimal(row["valor"]))
                for row in response.json()
            ]
        except (httpx.HTTPError, KeyError, TypeError, ValueError, ArithmeticError) as error:
            raise IndexUnavailable("não foi possível consultar o Banco Central") from error
        if self.transport is None:
            self._cache[key] = result
        return result
