"""Quanto os mesmos aportes valeriam no CDI ou corrigidos pelo IPCA.

Cada aporte ou retirada é levado da sua data até hoje. Sem impostos nem taxas.
"""

import calendar
import datetime as dt
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.services.indices import CDI_DAILY, IPCA_MONTHLY, IndexProvider, IndexUnavailable, Series
from app.services.portfolio import scoped_cash, summarize
from app.services.positions import round_cents

Flows = list[tuple[dt.date, int]]


def cdi_value(flows: Flows, series: Series) -> int:
    total = Decimal(0)
    for day, amount in flows:
        factor = Decimal(1)
        for date, rate in series:
            if date >= day:
                factor *= 1 + rate / 100
        total += amount * factor
    return round_cents(total)


def ipca_value(flows: Flows, series: Series) -> int:
    """No mês do aporte, a variação entra proporcional aos dias que faltavam."""
    total = Decimal(0)
    for day, amount in flows:
        factor = Decimal(1)
        for month, rate in series:
            if (month.year, month.month) > (day.year, day.month):
                factor *= 1 + rate / 100
            elif (month.year, month.month) == (day.year, day.month):
                length = calendar.monthrange(day.year, day.month)[1]
                factor *= (1 + rate / 100) ** (Decimal(length - day.day) / length)
        total += amount * factor
    return round_cents(total)


def compare(
    db: Session, owner: int | None, provider: IndexProvider, today: dt.date
) -> schemas.BenchmarkOut:
    summary = summarize(db, owner)
    flows = [
        (m.date, m.amount_cents if m.kind == "deposit" else -m.amount_cents)
        for m in db.scalars(scoped_cash(select(models.CashMovement), owner))
        if m.date <= today
    ]
    result = schemas.BenchmarkOut(
        contributed_cents=sum(amount for _, amount in flows),
        current_cents=summary.value_cents + summary.cash_cents,
        missing_quotes=summary.missing_quotes,
        since=min((day for day, _ in flows), default=None),
        cdi=None,
        ipca=None,
        errors=[],
    )
    if result.since is None:
        return result

    yesterday = today - dt.timedelta(days=1)
    for name, code, start, calculate in (
        ("cdi", CDI_DAILY, result.since, cdi_value),
        ("ipca", IPCA_MONTHLY, result.since.replace(day=1), ipca_value),
    ):
        try:
            series = provider.series(code, start, yesterday) if start <= yesterday else []
        except IndexUnavailable as error:
            result.errors.append(f"{name.upper()}: {error}")
            continue
        if not series:
            result.errors.append(f"{name.upper()}: nada publicado no período ainda")
            continue
        setattr(
            result,
            name,
            schemas.IndexValue(value_cents=calculate(flows, series), until=series[-1][0]),
        )
    return result
