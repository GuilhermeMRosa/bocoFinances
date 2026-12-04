import datetime as dt
import re
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

AssetClass = Literal["stock", "fii", "etf", "bdr"]
TransactionKind = Literal["buy", "sell", "dividend"]
CashKind = Literal["deposit", "withdrawal"]

# limites generosos, só para barrar erro de digitação e estouro de inteiro
Cents = Annotated[int, Field(strict=True, gt=0, le=10**11)]
Fees = Annotated[int, Field(strict=True, ge=0, le=10**11)]
Quantity = Annotated[int, Field(strict=True, ge=0, le=10**7)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]

FRACTIONAL = re.compile(r"^([A-Z]{4}\d{1,2})F$")
TICKER = re.compile(r"^[A-Z0-9]{4,12}$")


def normalize_ticker(value: str) -> str:
    ticker = value.strip().upper()
    if match := FRACTIONAL.match(ticker):
        ticker = match.group(1)
    if not TICKER.match(ticker):
        raise ValueError("ticker inválido")
    return ticker


class OwnerIn(BaseModel):
    name: Name


class OwnerOut(OwnerIn):
    model_config = ConfigDict(from_attributes=True)

    id: int


class AssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticker: str
    asset_class: AssetClass


class TransactionIn(BaseModel):
    owner_id: int
    ticker: str
    asset_class: AssetClass
    kind: TransactionKind
    date: dt.date
    quantity: Quantity = 0
    price_cents: Cents
    fees_cents: Fees = 0
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""

    @field_validator("ticker")
    @classmethod
    def _ticker(cls, value: str) -> str:
        return normalize_ticker(value)

    @model_validator(mode="after")
    def _quantity(self):
        if self.kind == "dividend":
            self.quantity = 0
        elif self.quantity == 0:
            raise ValueError("informe a quantidade")
        return self


class TransactionOut(BaseModel):
    id: int
    owner_id: int
    owner_name: str
    ticker: str
    asset_class: AssetClass
    kind: TransactionKind
    date: dt.date
    quantity: int
    price_cents: int
    fees_cents: int
    notes: str


class CashMovementIn(BaseModel):
    owner_id: int
    date: dt.date
    kind: CashKind
    amount_cents: Cents


class CashMovementOut(CashMovementIn):
    id: int
    owner_name: str


class QuoteIn(BaseModel):
    price_cents: Cents


class PositionOut(BaseModel):
    asset_id: int
    ticker: str
    asset_class: AssetClass
    quantity: int
    average_price_cents: int
    cost_cents: int
    quote_cents: int | None
    quote_at: dt.datetime | None
    value_cents: int | None
    unrealized_cents: int | None


class ClassShare(BaseModel):
    asset_class: AssetClass
    value_cents: int


class OwnerContribution(BaseModel):
    owner_id: int
    owner_name: str
    contributed_cents: int


class SummaryOut(BaseModel):
    cost_cents: int
    value_cents: int
    unrealized_cents: int
    quoted_cost_cents: int
    missing_quotes: int
    realized_cents: int
    dividends_cents: int
    contributed_cents: int
    cash_cents: int
    contributions: list[OwnerContribution]
    distribution: list[ClassShare]
