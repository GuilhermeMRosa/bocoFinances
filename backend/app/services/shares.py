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


def set_division(db: Session, data: schemas.DivisionIn) -> None:
    """Grava o método e, se vierem, os percentuais. Levanta ValueError se não fechar."""
    owners = {o.id: o for o in db.scalars(select(models.Owner))}
    if data.percents is not None:
        if unknown := [p.owner_id for p in data.percents if p.owner_id not in owners]:
            raise ValueError(f"pessoa não encontrada: {unknown[0]}")
        agreed = {p.owner_id: p.basis_points for p in data.percents}
        for owner in owners.values():
            owner.joint_basis_points = agreed.get(owner.id)
    if data.method == "custom" and not any(o.joint_basis_points for o in owners.values()):
        raise ValueError("informe os percentuais da divisão personalizada")
    row = db.get(models.AppSettings, 1)
    if row is None:
        row = models.AppSettings(id=1)
        db.add(row)
    row.split_method = data.method
    db.commit()


def split_pool(db: Session) -> schemas.SharesOut:
    pool = summarize(db, JOINT)
    total = pool.value_cents + pool.cash_cents

    query = scoped_cash(select(models.CashMovement), JOINT).order_by(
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
    agreed = {o.id: Decimal(o.joint_basis_points) for o in owners if o.joint_basis_points}
    by_custom = allocate(total, agreed)
    row = db.get(models.AppSettings, 1)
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
        method=row.split_method if row else "proportion",
        custom_defined=bool(agreed),
        total_cents=total,
        invested_cents=pool.value_cents,
        cash_cents=pool.cash_cents,
        estimated_movements=estimated,
        people=people,
    )
