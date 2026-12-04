import datetime as dt

from sqlalchemy import JSON, ForeignKey, String, false, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Wallet(Base):
    """Carteira conjunta. A de id 0 é a primeira, que sempre existe."""

    __tablename__ = "wallets"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(30))
    split_method: Mapped[str] = mapped_column(
        String(12), default="proportion", server_default="proportion"
    )


class WalletMember(Base):
    """Parte combinada de uma pessoa na divisão personalizada."""

    __tablename__ = "wallet_members"

    wallet_id: Mapped[int] = mapped_column(ForeignKey("wallets.id"), primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("owners.id"), primary_key=True)
    basis_points: Mapped[int]  # 5000 = 50%


class Owner(Base):
    __tablename__ = "owners"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticker: Mapped[str] = mapped_column(String(12), unique=True)
    asset_class: Mapped[str] = mapped_column(String(10))


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    # sem dono: carteira conjunta
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("owners.id"), index=True)
    # carteira conjunta a que pertence; 0 é a primeira, e fica 0 no que é individual
    wallet_id: Mapped[int] = mapped_column(default=0, server_default="0", index=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))
    date: Mapped[dt.date]  # dia da negociação; em provento, o do pagamento
    settlement_date: Mapped[dt.date | None]  # dia em que o dinheiro se moveu, se informado
    quantity: Mapped[int]  # em cripto, em unidades de 0,00000001
    price_cents: Mapped[int]
    # valor da operação sem taxas, quando quantidade x preço não o reproduz (cripto)
    amount_cents: Mapped[int | None]
    fees_cents: Mapped[int] = mapped_column(default=0)
    notes: Mapped[str] = mapped_column(String(200), default="")
    # cotação consultada na hora de lançar, só como conferência
    reference_price_cents: Mapped[int | None]
    reference_at: Mapped[dt.datetime | None]
    # identifica a linha do extrato da B3, para não importar duas vezes
    import_hash: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)

    owner: Mapped[Owner | None] = relationship()
    asset: Mapped[Asset] = relationship()


class CashMovement(Base):
    __tablename__ = "cash_movements"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("owners.id"), index=True)
    # carteira conjunta a que pertence; 0 é a primeira, e fica 0 no que é individual
    wallet_id: Mapped[int] = mapped_column(default=0, server_default="0", index=True)
    date: Mapped[dt.date]
    kind: Mapped[str] = mapped_column(String(10))
    amount_cents: Mapped[int]
    shared: Mapped[bool] = mapped_column(default=True, server_default=true())
    # quanto a carteira conjunta valia logo antes, usado no método de cotas
    pool_value_cents: Mapped[int | None]

    owner: Mapped[Owner] = relationship()


class PriceCache(Base):
    __tablename__ = "price_cache"

    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), primary_key=True)
    price_cents: Mapped[int]
    fetched_at: Mapped[dt.datetime]
    source: Mapped[str] = mapped_column(String(120))
    market_at: Mapped[dt.datetime | None]  # horário do preço na fonte, se informado
    needs_review: Mapped[bool] = mapped_column(default=False, server_default=false())


class FixedIncome(Base):
    __tablename__ = "fixed_income"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("owners.id"), index=True)
    # carteira conjunta a que pertence; 0 é a primeira, e fica 0 no que é individual
    wallet_id: Mapped[int] = mapped_column(default=0, server_default="0", index=True)
    name: Mapped[str] = mapped_column(String(60))
    date: Mapped[dt.date]
    invested_cents: Mapped[int]
    value_cents: Mapped[int]  # valor atual, informado à mão

    owner: Mapped[Owner | None] = relationship()


class AuditLog(Base):
    """O que foi criado, editado ou apagado, e por onde."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[dt.datetime]
    origin: Mapped[str] = mapped_column(String(10))  # site ou mcp
    action: Mapped[str] = mapped_column(String(10))
    entity: Mapped[str] = mapped_column(String(12))
    entity_id: Mapped[int]
    summary: Mapped[str] = mapped_column(String(200))
    before: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    after: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))


class AppSettings(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    price_warning_percent: Mapped[int] = mapped_column(default=3)
