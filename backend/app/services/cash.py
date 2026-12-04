"""De onde vem o saldo: o que entrou menos o que saiu, até uma data.

Compras e vendas contam no dia da negociação. O que ainda não liquidou aparece à parte.
"""

import datetime as dt
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.services.portfolio import _operation, scoped, scoped_cash
from app.services.settlement import settlement_of


def statement(db: Session, owner: int | None, until: dt.date) -> schemas.CashStatement:
    people: dict[str, int] = defaultdict(int)
    for m in db.scalars(scoped_cash(select(models.CashMovement), owner)):
        if m.date <= until:
            people[m.owner.name] += m.amount_cents if m.kind == "deposit" else -m.amount_cents

    totals = dict.fromkeys(("buy", "sell", "dividend"), 0)
    fees = unsettled_sales = unsettled_buys = 0
    for t in db.scalars(scoped(select(models.Transaction), models.Transaction, owner)):
        if t.date > until:
            continue
        gross = t.price_cents if t.kind == "dividend" else _operation(t).gross_cents
        totals[t.kind] += gross
        fees += t.fees_cents
        due, _ = settlement_of(t.kind, t.asset.asset_class, t.date, t.settlement_date)
        if due and due > until:
            if t.kind == "sell":
                unsettled_sales += gross - t.fees_cents
            else:
                unsettled_buys += gross + t.fees_cents

    fixed = sum(
        f.invested_cents
        for f in db.scalars(scoped(select(models.FixedIncome), models.FixedIncome, owner))
        if f.date <= until
    )
    contributed = sum(people.values())
    return schemas.CashStatement(
        until=until,
        people=[schemas.PersonAmount(name=n, amount_cents=v) for n, v in sorted(people.items())],
        contributed_cents=contributed,
        sales_cents=totals["sell"],
        dividends_cents=totals["dividend"],
        purchases_cents=totals["buy"],
        fees_cents=fees,
        fixed_income_cents=fixed,
        balance_cents=contributed
        + totals["sell"]
        + totals["dividend"]
        - totals["buy"]
        - fees
        - fixed,
        unsettled_sales_cents=unsettled_sales,
        unsettled_purchases_cents=unsettled_buys,
    )
