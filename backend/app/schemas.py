import datetime as dt
import re
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.services.positions import CRYPTO_SCALE, round_cents

AssetClass = Literal["stock", "fii", "etf", "bdr", "crypto"]
ListedClass = Literal["stock", "fii", "etf", "bdr"]
TransactionKind = Literal["buy", "sell", "dividend"]
CashKind = Literal["deposit", "withdrawal"]

# limites generosos, só para barrar erro de digitação e estouro de inteiro
Cents = Annotated[int, Field(strict=True, gt=0, le=10**11)]
Fees = Annotated[int, Field(strict=True, ge=0, le=10**11)]
# em cripto a quantidade vem em unidades de 0,00000001, por isso o teto maior
Quantity = Annotated[int, Field(strict=True, ge=0, le=10**15)]
MAX_LISTED_QUANTITY = 10**7
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]

FRACTIONAL = re.compile(r"^([A-Z]{4}\d{1,2})F$")
TICKER = re.compile(r"^[A-Z0-9]{4,12}$")
CRYPTO_TICKER = re.compile(r"^[A-Z0-9]{2,12}$")


def normalize_ticker(value: str, crypto: bool = False) -> str:
    ticker = value.strip().upper()
    if not crypto and (match := FRACTIONAL.match(ticker)):
        ticker = match.group(1)
    if not (CRYPTO_TICKER if crypto else TICKER).match(ticker):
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
    owner_id: int | None = None  # None: carteira conjunta
    ticker: str
    asset_class: AssetClass
    kind: TransactionKind
    date: dt.date
    quantity: Quantity = 0
    price_cents: Fees = 0
    amount_cents: Cents | None = None  # só cripto: valor da operação sem taxas
    fees_cents: Fees = 0
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    reference_price_cents: Cents | None = None
    reference_at: dt.datetime | None = None

    @model_validator(mode="after")
    def _consistent(self):
        crypto = self.asset_class == "crypto"
        self.ticker = normalize_ticker(self.ticker, crypto)
        if self.kind == "dividend":
            self.quantity, self.amount_cents = 0, None
        elif self.quantity == 0:
            raise ValueError("informe a quantidade")
        elif crypto:
            # quem manda é o valor pago; o preço unitário sai dele
            if self.amount_cents is None:
                self.amount_cents = round_cents(
                    Decimal(self.quantity) * self.price_cents / CRYPTO_SCALE
                )
            if self.amount_cents <= 0:
                raise ValueError("informe o valor da operação")
            self.price_cents = round_cents(
                Decimal(self.amount_cents) * CRYPTO_SCALE / self.quantity
            )
        else:
            self.amount_cents = None
            if self.quantity > MAX_LISTED_QUANTITY:
                raise ValueError("quantidade grande demais")
        if self.price_cents <= 0:
            raise ValueError("informe o preço")
        return self


class TransactionOut(BaseModel):
    id: int
    owner_id: int | None
    owner_name: str
    ticker: str
    asset_class: AssetClass
    kind: TransactionKind
    date: dt.date
    quantity: int
    price_cents: int
    amount_cents: int | None
    fees_cents: int
    notes: str
    reference_price_cents: int | None
    reference_at: dt.datetime | None


class CashMovementIn(BaseModel):
    owner_id: int
    date: dt.date
    kind: CashKind
    amount_cents: Cents
    shared: bool = True
    pool_value_cents: Fees | None = None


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
    quote_source: str | None
    quote_needs_review: bool
    value_cents: int | None
    unrealized_cents: int | None


class ClassShare(BaseModel):
    asset_class: AssetClass | Literal["fixed"]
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


class BatchItem(BaseModel):
    ticker: str
    asset_class: ListedClass
    quantity: Annotated[int, Field(strict=True, gt=0, le=MAX_LISTED_QUANTITY)]
    price_cents: Cents
    fees_cents: Fees = 0

    @field_validator("ticker")
    @classmethod
    def _ticker(cls, value: str) -> str:
        return normalize_ticker(value)


class BatchIn(BaseModel):
    """Distribuição do saldo conjunto: várias compras gravadas juntas."""

    date: dt.date
    items: Annotated[list[BatchItem], Field(min_length=1, max_length=50)]


class FixedIncomeIn(BaseModel):
    owner_id: int | None = None
    name: Name
    date: dt.date
    invested_cents: Cents
    value_cents: Fees


class FixedIncomeOut(FixedIncomeIn):
    id: int
    owner_name: str


class Slice(BaseModel):
    share: float
    value_cents: int


class PersonShare(BaseModel):
    owner_id: int
    owner_name: str
    contributed_cents: int
    proportion: Slice
    quotas: Slice


class SharesOut(BaseModel):
    total_cents: int
    invested_cents: int
    cash_cents: int
    estimated_movements: int
    people: list[PersonShare]


class ReferenceOut(BaseModel):
    price_cents: int
    at: dt.datetime
    source: str


class RefreshFailure(BaseModel):
    ticker: str
    error: str


class RefreshOut(BaseModel):
    updated: list[str]
    recent: list[str]
    failed: list[RefreshFailure]


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    at: dt.datetime
    origin: str
    action: str
    entity: str
    entity_id: int
    summary: str
    before: dict | None
    after: dict | None


class SettingsIn(BaseModel):
    price_warning_percent: Annotated[int, Field(strict=True, ge=1, le=100)]


class SettingsOut(SettingsIn):
    brapi_configured: bool
