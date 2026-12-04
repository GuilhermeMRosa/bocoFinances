import datetime as dt

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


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
    owner_id: Mapped[int] = mapped_column(ForeignKey("owners.id"), index=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))
    date: Mapped[dt.date]
    quantity: Mapped[int]
    price_cents: Mapped[int]
    fees_cents: Mapped[int] = mapped_column(default=0)
    notes: Mapped[str] = mapped_column(String(200), default="")

    owner: Mapped[Owner] = relationship()
    asset: Mapped[Asset] = relationship()


class CashMovement(Base):
    __tablename__ = "cash_movements"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("owners.id"), index=True)
    date: Mapped[dt.date]
    kind: Mapped[str] = mapped_column(String(10))
    amount_cents: Mapped[int]

    owner: Mapped[Owner] = relationship()


class PriceCache(Base):
    __tablename__ = "price_cache"

    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), primary_key=True)
    price_cents: Mapped[int]
    fetched_at: Mapped[dt.datetime]
    source: Mapped[str] = mapped_column(String(20))
