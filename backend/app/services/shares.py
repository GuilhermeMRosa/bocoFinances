"""Quanto da carteira conjunta é de cada pessoa, por três métodos.

Proporção: parte igual à fatia do total que a pessoa colocou.
Cotas: cada aporte compra cotas pelo valor da carteira naquele momento.
Personalizada: percentual combinado entre as pessoas, não importa quanto cada uma colocou.
"""

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.services import wallets
from app.services.portfolio import JOINT, scoped_cash, summarize


@dataclass(frozen=True)
class Movement:
    owner_id: int
    amount_cents: int  # negativo em retirada
    pool_value_cents: int | None


def quota_units(movements: list[Movement]) -> tuple[dict[int, Decimal], int]:
    """Cotas de cada pessoa e quantos movimentos ficaram sem o valor da carteira."""
    units: dict[int, Decimal] = defaultdict(Decimal)
    price = Decimal(1)
    estimated = 0
    for m in movements:
        total = sum(units.values())
        if total <= 0:
            price = Decimal(1)
        elif m.pool_value_cents:
            price = m.pool_value_cents / total
        else:
            estimated += 1  # mantém o preço da cota anterior
        units[m.owner_id] += m.amount_cents / price
    return units, estimated


def allocate(total_cents: int, weights: dict[int, Decimal]) -> dict[int, tuple[float, int]]:
    """Divide o total pelos pesos sem perder nem sobrar centavo."""
    whole = sum(weights.values())
    if whole <= 0:
        return {key: (0.0, 0) for key in weights}
    result = {}
    accumulated = Decimal(0)
    previous = 0
    for key, weight in weights.items():
        accumulated += weight
        edge = int((total_cents * accumulated / whole).to_integral_value())
        result[key] = (float(weight / whole), edge - previous)
        previous = edge
    return result


def _slice(allocation: dict[int, tuple[float, int]], owner_id: int) -> schemas.Slice:
    share, value = allocation.get(owner_id, (0.0, 0))
    return schemas.Slice(share=share, value_cents=value)


def _members(db: Session, wallet_id: int) -> list[models.WalletMember]:
    return list(db.scalars(select(models.WalletMember).filter_by(wallet_id=wallet_id)))


def set_division(db: Session, data: schemas.DivisionIn, wallet_id: int) -> None:
    """Grava o método e, se vierem, os percentuais. Levanta ValueError se não fechar."""
    wallet = wallets.stored(db, wallet_id)
    db.flush()
    if data.percents is not None:
        known = set(db.scalars(select(models.Owner.id)))
        if unknown := [p.owner_id for p in data.percents if p.owner_id not in known]:
            raise ValueError(f"pessoa não encontrada: {unknown[0]}")
        for member in _members(db, wallet_id):
            db.delete(member)
        db.flush()
        db.add_all(
            models.WalletMember(
                wallet_id=wallet_id, owner_id=p.owner_id, basis_points=p.basis_points
            )
            for p in data.percents
            if p.basis_points
        )
        db.flush()
    if data.method == "custom" and not _members(db, wallet_id):
        db.rollback()
        raise ValueError("informe os percentuais da divisão personalizada")
    wallet.split_method = data.method
    db.commit()


def split_pool(db: Session, wallet_id: int = JOINT) -> schemas.SharesOut:
    """Levanta ValueError se a carteira não existe."""
    wallet = wallets.require_wallet(db, wallet_id)
    scope = -wallet_id
    pool = summarize(db, scope)
    total = pool.value_cents + pool.cash_cents

    query = scoped_cash(select(models.CashMovement), scope).order_by(
        models.CashMovement.date, models.CashMovement.id
    )
    movements = [
        Movement(
            m.owner_id,
            m.amount_cents if m.kind == "deposit" else -m.amount_cents,
            m.pool_value_cents,
        )
        for m in db.scalars(query)
    ]
    contributed: dict[int, Decimal] = defaultdict(Decimal)
    for m in movements:
        contributed[m.owner_id] += m.amount_cents
    units, estimated = quota_units(movements)

    by_proportion = allocate(total, contributed)
    by_quotas = allocate(total, {key: units[key] for key in contributed})

    owners = db.scalars(select(models.Owner).order_by(models.Owner.name)).all()
    points = {m.owner_id: m.basis_points for m in _members(db, wallet_id)}
    agreed = {o.id: Decimal(points[o.id]) for o in owners if o.id in points}
    by_custom = allocate(total, agreed)
    people = [
        schemas.PersonShare(
            owner_id=o.id,
            owner_name=o.name,
            contributed_cents=int(contributed.get(o.id, 0)),
            proportion=_slice(by_proportion, o.id),
            quotas=_slice(by_quotas, o.id),
            custom=_slice(by_custom, o.id),
        )
        for o in owners
        if o.id in contributed or o.id in agreed
    ]
    return schemas.SharesOut(
        wallet_id=wallet_id,
        name=wallet.name,
        method=wallet.split_method,
        custom_defined=bool(agreed),
        total_cents=total,
        invested_cents=pool.value_cents,
        cash_cents=pool.cash_cents,
        estimated_movements=estimated,
        people=people,
    )
