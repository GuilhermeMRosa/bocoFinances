import datetime as dt
from decimal import ROUND_HALF_UP, Decimal

import httpx

from app.services.quotes.base import Quote, QuoteError

URL = "https://brapi.dev/api/quote/"


class BrapiProvider:
    def __init__(self, token: str = "", transport: httpx.BaseTransport | None = None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        self.client = httpx.Client(headers=headers, timeout=10, transport=transport)

    def get(self, ticker: str) -> Quote:
        try:
            response = self.client.get(URL + ticker)
        except httpx.HTTPError as error:
            raise QuoteError("sem conexão com a brapi", stop=True) from error
        if response.status_code == 401:
            raise QuoteError("a brapi exige um token válido em BRAPI_TOKEN (.env)", stop=True)
        if response.status_code == 429:
            raise QuoteError("limite de consultas da brapi atingido", stop=True)
        if response.status_code != 200:
            raise QuoteError(f"a brapi não retornou {ticker} (erro {response.status_code})")
        try:
            result = response.json(parse_float=Decimal)["results"][0]
            price = Decimal(result["regularMarketPrice"])
            cents = int((price * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        except (KeyError, IndexError, TypeError, ValueError, ArithmeticError) as error:
            raise QuoteError(f"resposta sem preço para {ticker}") from error
        if cents <= 0:
            raise QuoteError(f"preço inválido para {ticker}")
        return Quote(cents, _local_time(result.get("regularMarketTime")), "brapi")


def _local_time(value) -> dt.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        moment = dt.datetime.fromisoformat(value)
    except ValueError:
        return None
    return moment.astimezone().replace(tzinfo=None) if moment.tzinfo else moment
