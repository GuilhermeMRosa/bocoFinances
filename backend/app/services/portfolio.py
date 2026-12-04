"""Junta os lançamentos do banco com as regras de posição."""

import datetime as dt
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import Select, select
from sqlalchemy.orm import Session, object_session

from app import models, schemas
from app.services.positions import (
    CRYPTO_SCALE,
    Operation,
    Position,
    calculate_position,
    round_cents,
)
from app.services.settlement import settlement_of


def scale_of(asset_class: str) -> int:
    return CRYPTO_SCALE if asset_class == "crypto" else 1


def _operation(t: models.Transaction) -> Operation:
    return Operation(
        t.kind,
        t.date,
        t.quantity,
        t.price_cents,
        t.fees_cents,
        order=t.id,
        amount_cents=t.amount_cents,
        scale=scale_of(t.asset.asset_class),
    )


JOINT = 0  # filtro "carteira conjunta"; ids de donos começam em 1
JOINT_NAME = "Conjunta"  # nome padrão, o usuário pode trocar
RESERVED_NAMES = ("conjunta", "todos", "todas")


def joint_name(db: Session) -> str:
    with db.no_autoflush:
        row = db.get(models.AppSettings, 1)
    return row.joint_name if row else JOINT_NAME


def owner_label(item: models.Transaction | models.FixedIncome) -> str:
    return item.owner.name if item.owner else joint_name(object_session(item))


def rename_joint(db: Session, name: str) -> str:
    """Levanta ValueError se o nome confundir com uma pessoa ou um filtro."""
    folded = name.casefold()
    taken = [o.casefold() for o in db.scalars(select(models.Owner.name))]
    if folded in taken or (folded in RESERVED_NAMES and folded != JOINT_NAME.casefold()):
        raise ValueError("esse nome já é usado por uma pessoa ou por um filtro")
    row = db.get(models.AppSettings, 1)
    if row is None:
        row = models.AppSettings(id=1)
        db.add(row)
    row.joint_name = name
    db.commit()
    return name


def scoped(query: Select, model, owner: int | None) -> Select:
    """None: tudo. JOINT: só a carteira conjunta. Outro valor: só aquela pessoa."""
    if owner is None:
        return query
    return query.where(model.owner_id.is_(None) if owner == JOINT else model.owner_id == owner)


def scoped_cash(query: Select, owner: int | None) -> Select:
    """Aporte conjunto pertence à carteira conjunta, e não ao saldo da pessoa."""
    movement = models.CashMovement
    if owner is None:
        return query
    if owner == JOINT:
        return query.where(movement.shared)
    return query.where(movement.owner_id == owner, ~movement.shared)


def check_history(db: Session, owner_id: int | None, asset_id: int) -> None:
    """Levanta InsufficientQuantity se o histórico deixar a posição negativa."""
    query = select(models.Transaction).filter_by(owner_id=owner_id, asset_id=asset_id)
    calculate_position(_operation(t) for t in db.scalars(query))


def _positions(db: Session, owner_id: int | None) -> dict[int, Position]:
    """Posição por ativo. O preço médio é calculado por dono e depois somado."""
    query = scoped(select(models.Transaction), models.Transaction, owner_id)
    grouped = defaultdict(list)
    for t in db.scalars(query):
        grouped[(t.owner_id, t.asset_id)].append(_operation(t))

    totals: dict[int, Position] = defaultdict(Position)
    for (_, asset_id), operations in grouped.items():
        position = calculate_position(operations)
        total = totals[asset_id]
        total.quantity += position.quantity
        total.cost_cents += position.cost_cents
        total.realized_cents += position.realized_cents
        total.dividends_cents += position.dividends_cents
    return totals


def _open_positions(db: Session, totals: dict[int, Position]) -> list[schemas.PositionOut]:
    result = []
    for asset_id, position in totals.items():
        if position.quantity == 0:
            continue
        asset = db.get_one(models.Asset, asset_id)
        quote = db.get(models.PriceCache, asset_id)
        scale = scale_of(asset.asset_class)
        value = (
            round_cents(Decimal(position.quantity) * quote.price_cents / scale) if quote else None
        )
        result.append(
            schemas.PositionOut(
                asset_id=asset_id,
                ticker=asset.ticker,
                asset_class=asset.asset_class,
                quantity=position.quantity,
                average_price_cents=round_cents(
                    Decimal(position.cost_cents) * scale / position.quantity
                ),
                cost_cents=position.cost_cents,
                quote_cents=quote.price_cents if quote else None,
                quote_at=quote.fetched_at if quote else None,
                quote_source=quote.source if quote else None,
                quote_needs_review=bool(quote and quote.needs_review),
                value_cents=value,
                unrealized_cents=None if value is None else value - position.cost_cents,
            )
        )
    return sorted(result, key=lambda p: (p.asset_class, p.ticker))


def list_positions(db: Session, owner_id: int | None) -> list[schemas.PositionOut]:
    return _open_positions(db, _positions(db, owner_id))


def summarize(db: Session, owner_id: int | None) -> schemas.SummaryOut:
    totals = _positions(db, owner_id)
    positions = _open_positions(db, totals)
    quoted = [p for p in positions if p.value_cents is not None]

    # ativo sem cotação entra no valor pelo custo
    distribution = defaultdict(int)
    for p in positions:
        distribution[p.asset_class] += p.cost_cents if p.value_cents is None else p.value_cents

    owners = select(models.Owner).order_by(models.Owner.name)
    if owner_id not in (None, JOINT):
        owners = owners.filter_by(id=owner_id)
    movements = scoped_cash(select(models.CashMovement), owner_id)
    transactions = scoped(select(models.Transaction), models.Transaction, owner_id)
    fixed = db.scalars(scoped(select(models.FixedIncome), models.FixedIncome, owner_id)).all()
    fixed_invested = sum(f.invested_cents for f in fixed)
    fixed_value = sum(f.value_cents for f in fixed)
    if fixed:
        distribution["fixed"] = fixed_value

    contributed = defaultdict(int)
    for m in db.scalars(movements):
        contributed[m.owner_id] += m.amount_cents if m.kind == "deposit" else -m.amount_cents

    cash = sum(contributed.values()) - fixed_invested
    unsettled = 0
    today = dt.date.today()
    for t in db.scalars(transactions):
        if t.kind == "buy":
            cash -= _operation(t).gross_cents + t.fees_cents
        elif t.kind == "sell":
            received = _operation(t).gross_cents - t.fees_cents
            cash += received
            due, _ = settlement_of(t.kind, t.asset.asset_class, t.date, t.settlement_date)
            if due and due > today:
                unsettled += received
        else:
            cash += t.price_cents - t.fees_cents

    return schemas.SummaryOut(
        cost_cents=sum(p.cost_cents for p in positions) + fixed_invested,
        value_cents=sum(distribution.values()),
        unrealized_cents=sum(p.unrealized_cents for p in quoted) + fixed_value - fixed_invested,
        quoted_cost_cents=sum(p.cost_cents for p in quoted) + fixed_invested,
        missing_quotes=len(positions) - len(quoted),
        realized_cents=sum(p.realized_cents for p in totals.values()),
        dividends_cents=sum(p.dividends_cents for p in totals.values()),
        contributed_cents=sum(contributed.values()),
        cash_cents=cash,
        unsettled_sales_cents=unsettled,
        contributions=[
            schemas.OwnerContribution(
                owner_id=o.id, owner_name=o.name, contributed_cents=contributed[o.id]
            )
            for o in db.scalars(owners)
        ],
        distribution=[
            schemas.ClassShare(asset_class=c, value_cents=v)
            for c, v in sorted(distribution.items(), key=lambda item: -item[1])
        ],
    )
