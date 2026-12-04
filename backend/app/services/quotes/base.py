"""Interface de provedor de cotação. Trocar de provedor é implementar `get`."""

import datetime as dt
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Quote:
    price_cents: int
    market_at: dt.datetime | None
    source: str


class QuoteError(Exception):
    """Falha ao consultar. `stop` indica que não adianta tentar os outros ativos."""

    def __init__(self, message: str, stop: bool = False):
        super().__init__(message)
        self.stop = stop


class QuoteProvider(Protocol):
    def get(self, ticker: str) -> Quote: ...
