"""Criar, editar e apagar lançamentos e aportes, registrando no histórico.

O site e o MCP passam por aqui, então as regras são as mesmas nos dois.
"""

import datetime as dt
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, object_session

from app import models, schemas
from app.services.portfolio import check_history, owner_label, scale_of
from app.services.positions import InsufficientQuantity, format_quantity
from app.services.wallets import name_of, require_wallet

SITE = "site"
MCP = "mcp"

KINDS = {"buy": "compra", "sell": "venda", "dividend": "provento"}
CASH_KINDS = {"deposit": "aporte", "withdrawal": "retirada"}


class EntryError(ValueError):
    def __init__(self, message: str, status: int = 422):
        self.status = status
        super().__init__(message)


def money(cents: int) -> str:
    text = f"{Decimal(cents) / 100:,.2f}"
    return "R$ " + text.replace(",", " ").replace(".", ",").replace(" ", ".")


def require[T](db: Session, model: type[T], key: int, label: str) -> T:
    found = db.get(model, key)
    if found is None:
        raise EntryError(f"{label} não encontrado", 404)
    return found


def log(
    db: Session,
    origin: str,
    action: str,
    entity: str,
    entity_id: int,
    summary: str,
    before: dict | None = None,
    after: dict | None = None,
) -> None:
    db.add(
        models.AuditLog(
            at=dt.datetime.now(),
            origin=origin,
            action=action,
            entity=entity,
            entity_id=entity_id,
            summary=summary[:200],
            before=before,
            after=after,
        )
    )


def transaction_data(t: models.Transaction) -> dict:
    scale = scale_of(t.asset.asset_class)
    gross = t.amount_cents if t.amount_cents is not None else t.quantity * t.price_cents
    dividend = t.kind == "dividend"
    return {
        "carteira": owner_label(t),
        "ativo": t.asset.ticker,
        "tipo": KINDS[t.kind],
        "data": t.date.isoformat(),
        "liquidação": t.settlement_date and t.settlement_date.isoformat(),
        "quantidade": None if dividend else format_quantity(t.quantity, scale),
        "preço": None if dividend else money(t.price_cents),
        "valor": money(t.price_cents if dividend else gross),
        "taxas": money(t.fees_cents),
        "observação": t.notes,
    }


def movement_data(m: models.CashMovement) -> dict:
    pool = m.pool_value_cents
    return {
        "pessoa": m.owner.name,
        "tipo": CASH_KINDS[m.kind],
        "data": m.date.isoformat(),
        "valor": money(m.amount_cents),
        "carteira conjunta": name_of(object_session(m), m.wallet_id) if m.shared else "não",
        "valor da carteira antes": None if pool is None else money(pool),
    }


def _describe_transaction(t: models.Transaction) -> str:
    data = transaction_data(t)
    return (
        f"{data['tipo']} de {data['ativo']} em {t.date:%d/%m/%Y}, "
        f"{data['valor']} ({data['carteira']})"
    )


def _describe_movement(m: models.CashMovement) -> str:
    data = movement_data(m)
    return f"{data['tipo']} de {data['pessoa']} em {m.date:%d/%m/%Y}, {data['valor']}"


def _asset(db: Session, data: schemas.TransactionIn, editing_id: int | None) -> models.Asset:
    asset = db.scalar(select(models.Asset).filter_by(ticker=data.ticker))
    if asset is None:
        asset = models.Asset(ticker=data.ticker, asset_class=data.asset_class)
        db.add(asset)
    elif (asset.asset_class == "crypto") != (data.asset_class == "crypto"):
        # a quantidade tem outra unidade em cripto: trocar estragaria o histórico
        others = select(models.Transaction.id).filter_by(asset_id=asset.id)
        if editing_id is not None:
            others = others.where(models.Transaction.id != editing_id)
        if db.scalar(others.limit(1)) is not None:
            raise EntryError(f"{data.ticker} já existe com outra classe")
    asset.asset_class = data.asset_class  # o último lançamento corrige a classe
    db.flush()
    return asset


def _wallet(db: Session, wallet_id: int) -> None:
    try:
        require_wallet(db, wallet_id)
    except ValueError as failure:
        raise EntryError(str(failure)) from failure


def _fill(db: Session, t: models.Transaction, data: schemas.TransactionIn) -> None:
    owner = None
    if data.owner_id is not None:
        owner = require(db, models.Owner, data.owner_id, "dono")
    _wallet(db, data.wallet_id)
    t.asset = _asset(db, data, t.id)
    t.owner = owner
    for field, value in data.model_dump(exclude={"ticker", "asset_class", "owner_id"}).items():
        setattr(t, field, value)


def _check(db: Session, *keys: tuple[int | None, int, int]) -> None:
    db.flush()
    try:
        for key in set(keys):
            check_history(db, *key)
    except InsufficientQuantity as error:
        db.rollback()
        raise EntryError(f"posição insuficiente: {error}") from error


def _key(t: models.Transaction) -> tuple[int | None, int, int]:
    return t.owner_id, t.wallet_id, t.asset_id


def create_transactions(
    db: Session,
    items: list[schemas.TransactionIn],
    origin: str,
    hashes: list[str] | None = None,
) -> list[models.Transaction]:
    created = []
    for index, data in enumerate(items):
        t = models.Transaction(import_hash=hashes[index] if hashes else None)
        _fill(db, t, data)
        db.add(t)
        db.flush()
        created.append(t)
    _check(db, *(_key(t) for t in created))
    for t in created:
        log(
            db,
            origin,
            "criar",
            "lançamento",
            t.id,
            _describe_transaction(t),
            after=transaction_data(t),
        )
    db.commit()
    return created


def update_transaction(
    db: Session, transaction_id: int, data: schemas.TransactionIn, origin: str
) -> models.Transaction:
    t = require(db, models.Transaction, transaction_id, "lançamento")
    key = _key(t)
    before = transaction_data(t)
    _fill(db, t, data)
    db.flush()
    _check(db, key, _key(t))
    log(
        db,
        origin,
        "editar",
        "lançamento",
        t.id,
        _describe_transaction(t),
        before,
        transaction_data(t),
    )
    db.commit()
    return t


def delete_transaction(db: Session, transaction_id: int, origin: str) -> str:
    t = require(db, models.Transaction, transaction_id, "lançamento")
    key = _key(t)
    summary, before = _describe_transaction(t), transaction_data(t)
    db.delete(t)
    _check(db, key)
    log(db, origin, "apagar", "lançamento", transaction_id, summary, before)
    db.commit()
    return summary


def link_statement_line(
    db: Session,
    transaction_id: int,
    digest: str,
    origin: str,
    settlement: dt.date | None = None,
    date: dt.date | None = None,
    price_cents: int | None = None,
) -> models.Transaction:
    """Marca um lançamento feito à mão como a mesma operação de uma linha da B3."""
    t = require(db, models.Transaction, transaction_id, "lançamento")
    if t.import_hash and t.import_hash != digest:
        raise EntryError("esse lançamento já está ligado a outra linha da B3")
    if db.scalar(
        select(models.Transaction.id).where(
            models.Transaction.import_hash == digest, models.Transaction.id != t.id
        )
    ):
        raise EntryError("essa linha da B3 já foi importada")
    before = transaction_data(t)
    t.import_hash = digest
    t.date = date or t.date
    if price_cents:
        t.price_cents = price_cents
        t.amount_cents = None
    if t.kind != "dividend":
        t.settlement_date = settlement or t.settlement_date
    if t.settlement_date and t.settlement_date < t.date:
        db.rollback()
        raise EntryError("a liquidação não pode ser antes da negociação")
    _check(db, _key(t))
    log(
        db,
        origin,
        "editar",
        "lançamento",
        t.id,
        _describe_transaction(t),
        before,
        transaction_data(t),
    )
    db.commit()
    return t


def create_movement(db: Session, data: schemas.CashMovementIn, origin: str) -> models.CashMovement:
    owner = require(db, models.Owner, data.owner_id, "dono")
    _wallet(db, data.wallet_id)
    m = models.CashMovement(**data.model_dump(exclude={"owner_id"}), owner=owner)
    db.add(m)
    db.flush()
    log(db, origin, "criar", "aporte", m.id, _describe_movement(m), after=movement_data(m))
    db.commit()
    return m


def update_movement(
    db: Session, movement_id: int, data: schemas.CashMovementIn, origin: str
) -> models.CashMovement:
    m = require(db, models.CashMovement, movement_id, "aporte")
    owner = require(db, models.Owner, data.owner_id, "dono")
    _wallet(db, data.wallet_id)
    before = movement_data(m)
    for field, value in data.model_dump(exclude={"owner_id"}).items():
        setattr(m, field, value)
    m.owner = owner
    db.flush()
    log(db, origin, "editar", "aporte", m.id, _describe_movement(m), before, movement_data(m))
    db.commit()
    return m


def delete_movement(db: Session, movement_id: int, origin: str) -> str:
    m = require(db, models.CashMovement, movement_id, "aporte")
    summary, before = _describe_movement(m), movement_data(m)
    db.delete(m)
    log(db, origin, "apagar", "aporte", movement_id, summary, before)
    db.commit()
    return summary
