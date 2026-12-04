"""Junta os lançamentos do banco com as regras de posição."""

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.services.positions import Operation, Position, calculate_position


def _operation(t: models.Transaction) -> Operation:
    return Operation(t.kind, t.date, t.quantity, t.price_cents, t.fees_cents, order=t.id)


def check_history(db: Session, owner_id: int, asset_id: int) -> None:
    """Levanta InsufficientQuantity se o histórico deixar a posição negativa."""
    query = select(models.Transaction).filter_by(owner_id=owner_id, asset_id=asset_id)
    calculate_position(_operation(t) for t in db.scalars(query))


def _positions(db: Session, owner_id: int | None) -> dict[int, Position]:
    """Posição por ativo. O preço médio é calculado por dono e depois somado."""
    query = select(models.Transaction)
    if owner_id is not None:
        query = query.filter_by(owner_id=owner_id)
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
        value = position.quantity * quote.price_cents if quote else None
        result.append(
            schemas.PositionOut(
                asset_id=asset_id,
                ticker=asset.ticker,
                asset_class=asset.asset_class,
                quantity=position.quantity,
                average_price_cents=position.average_price_cents,
                cost_cents=position.cost_cents,
                quote_cents=quote.price_cents if quote else None,
                quote_at=quote.fetched_at if quote else None,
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
    movements = select(models.CashMovement)
    transactions = select(models.Transaction)
    if owner_id is not None:
        owners = owners.filter_by(id=owner_id)
        movements = movements.filter_by(owner_id=owner_id)
        transactions = transactions.filter_by(owner_id=owner_id)

    contributed = defaultdict(int)
    for m in db.scalars(movements):
        contributed[m.owner_id] += m.amount_cents if m.kind == "deposit" else -m.amount_cents

    cash = sum(contributed.values())
    for t in db.scalars(transactions):
        if t.kind == "buy":
            cash -= t.quantity * t.price_cents + t.fees_cents
        elif t.kind == "sell":
            cash += t.quantity * t.price_cents - t.fees_cents
        else:
            cash += t.price_cents - t.fees_cents

    return schemas.SummaryOut(
        cost_cents=sum(p.cost_cents for p in positions),
        value_cents=sum(distribution.values()),
        unrealized_cents=sum(p.unrealized_cents for p in quoted),
        quoted_cost_cents=sum(p.cost_cents for p in quoted),
        missing_quotes=len(positions) - len(quoted),
        realized_cents=sum(p.realized_cents for p in totals.values()),
        dividends_cents=sum(p.dividends_cents for p in totals.values()),
        contributed_cents=sum(contributed.values()),
        cash_cents=cash,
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
