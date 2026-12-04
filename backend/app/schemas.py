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
WalletId = Annotated[int, Field(ge=0, le=10**6)]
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
    wallet_id: WalletId = 0  # qual conjunta
    ticker: str
    asset_class: AssetClass
    kind: TransactionKind
    date: dt.date
    settlement_date: dt.date | None = None
    quantity: Quantity = 0
    price_cents: Fees = 0
    amount_cents: Cents | None = None  # só cripto: valor da operação sem taxas
    fees_cents: Fees = 0
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    reference_price_cents: Cents | None = None
    reference_at: dt.datetime | None = None

    @model_validator(mode="after")
    def _consistent(self):
        if self.owner_id is not None:
            self.wallet_id = 0
        crypto = self.asset_class == "crypto"
        self.ticker = normalize_ticker(self.ticker, crypto)
        if self.settlement_date and self.settlement_date < self.date:
            raise ValueError("a liquidação não pode ser antes da negociação")
        if self.kind == "dividend":
            self.settlement_date = None  # a data do provento já é a do pagamento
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
    wallet_id: int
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
    settlement_date: dt.date | None  # a informada
    expected_settlement: dt.date | None  # a informada ou a estimativa
    settlement_estimated: bool


class CashMovementIn(BaseModel):
    owner_id: int
    date: dt.date
    kind: CashKind
    amount_cents: Cents
    shared: bool = True
    wallet_id: WalletId = 0
    pool_value_cents: Fees | None = None

    @model_validator(mode="after")
    def _individual(self):
        if not self.shared:
            self.wallet_id = 0
        return self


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
    unsettled_sales_cents: int  # vendas já no saldo, mas que ainda não caíram na conta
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
    wallet_id: WalletId = 0
    items: Annotated[list[BatchItem], Field(min_length=1, max_length=50)]


class FixedIncomeIn(BaseModel):
    owner_id: int | None = None
    wallet_id: WalletId = 0
    name: Name
    date: dt.date
    invested_cents: Cents
    value_cents: Fees

    @model_validator(mode="after")
    def _individual(self):
        if self.owner_id is not None:
            self.wallet_id = 0
        return self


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
    custom: Slice


class WalletIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]


class WalletOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


SplitMethod = Literal["proportion", "quotas", "custom"]
BasisPoints = Annotated[int, Field(strict=True, ge=0, le=10000)]


class OwnerPercent(BaseModel):
    owner_id: int
    basis_points: BasisPoints  # 5000 = 50%


class DivisionIn(BaseModel):
    method: SplitMethod
    percents: list[OwnerPercent] | None = None  # None: mantém os que já existem

    @model_validator(mode="after")
    def complete(self):
        if self.percents is not None:
            owners = [p.owner_id for p in self.percents]
            if len(owners) != len(set(owners)):
                raise ValueError("pessoa repetida na divisão")
            if sum(p.basis_points for p in self.percents) != 10000:
                raise ValueError("os percentuais precisam somar 100%")
        return self


class SharesOut(BaseModel):
    wallet_id: int
    name: str
    method: SplitMethod
    custom_defined: bool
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


class MonthValue(BaseModel):
    month: str  # AAAA-MM
    value_cents: int


class AssetValue(BaseModel):
    ticker: str
    value_cents: int


class DividendReport(BaseModel):
    total_cents: int
    last_12_months_cents: int
    months: list[MonthValue]
    assets: list[AssetValue]


class SalesMonth(BaseModel):
    month: str
    asset_class: AssetClass
    sold_cents: int
    result_cents: int


class IndexValue(BaseModel):
    value_cents: int
    until: dt.date  # último dado publicado que entrou na conta


class BenchmarkOut(BaseModel):
    contributed_cents: int
    current_cents: int
    missing_quotes: int
    since: dt.date | None
    cdi: IndexValue | None
    ipca: IndexValue | None
    errors: list[str]


class ImportRow(BaseModel):
    hash: str
    date: dt.date  # negociação, estimada em compra e venda
    date_estimated: bool  # a planilha só informou a liquidação
    settlement_date: dt.date | None
    match_id: int | None = None  # lançamento do app que parece ser o mesmo
    kind: TransactionKind
    ticker: str
    asset_class: AssetClass
    quantity: int
    price_cents: int
    status: Literal["new", "similar", "imported"]
    detail: str


class HoldingRow(BaseModel):
    ticker: str
    b3_quantity: float
    app_quantity: int
    close_cents: int | None
    matches: bool


class BondRow(BaseModel):
    code: str
    name: str
    value_cents: int


class UpcomingRow(BaseModel):
    ticker: str
    label: str
    date: str  # como a B3 informa, às vezes sem data certa
    value_cents: int


class ImportPreview(BaseModel):
    kind: Literal["movements", "trades", "income", "upcoming", "position"]
    movements: list[ImportRow]
    upcoming: list[UpcomingRow]
    holdings: list[HoldingRow]
    bonds: list[BondRow]
    app_fixed_cents: int
    ignored: list[str]


class ImportItem(BaseModel):
    hash: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    date: dt.date
    settlement_date: dt.date | None = None
    kind: TransactionKind
    ticker: str
    asset_class: ListedClass
    quantity: Quantity = 0
    price_cents: Cents


class ImportLink(BaseModel):
    transaction_id: int
    hash: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    settlement_date: dt.date | None = None
    # preenchidos só quando o usuário manda corrigir com os dados da B3
    date: dt.date | None = None
    price_cents: Cents | None = None


class ImportConfirm(BaseModel):
    owner_id: int | None = None
    wallet_id: WalletId = 0
    items: Annotated[list[ImportItem], Field(min_length=1, max_length=2000)]


class ClosingPrice(BaseModel):
    ticker: str
    price_cents: Cents


class ClosingPrices(BaseModel):
    items: Annotated[list[ClosingPrice], Field(min_length=1, max_length=500)]


class ImportResult(BaseModel):
    created: int
    skipped: int


class PersonAmount(BaseModel):
    name: str
    amount_cents: int


class CashStatement(BaseModel):
    until: dt.date
    people: list[PersonAmount]
    contributed_cents: int
    sales_cents: int
    dividends_cents: int
    purchases_cents: int
    fees_cents: int
    fixed_income_cents: int
    balance_cents: int
    unsettled_sales_cents: int
    unsettled_purchases_cents: int


class SettingsIn(BaseModel):
    price_warning_percent: Annotated[int, Field(strict=True, ge=1, le=100)]


class SettingsOut(SettingsIn):
    brapi_configured: bool
