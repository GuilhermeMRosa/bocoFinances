"""Relatórios: proventos recebidos e resultado das vendas, mês a mês."""

import datetime as dt
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.services.portfolio import _operation, scoped
from app.services.positions import calculate_position


def _month(day: dt.date) -> str:
    return f"{day:%Y-%m}"


def _last_year_start(today: dt.date) -> str:
    """Primeiro mês da janela de 12 meses que termina no mês atual."""
    year, month = (today.year, 1) if today.month == 12 else (today.year - 1, today.month + 1)
    return f"{year:04d}-{month:02d}"


def dividends(db: Session, owner: int | None, today: dt.date) -> schemas.DividendReport:
    query = scoped(select(models.Transaction), models.Transaction, owner)
    by_month: dict[str, int] = defaultdict(int)
    by_asset: dict[str, int] = defaultdict(int)
    for t in db.scalars(query.filter_by(kind="dividend")):
        received = t.price_cents - t.fees_cents
        by_month[_month(t.date)] += received
        by_asset[t.asset.ticker] += received
    window = (_last_year_start(today), _month(today))
    return schemas.DividendReport(
        total_cents=sum(by_month.values()),
        last_12_months_cents=sum(v for m, v in by_month.items() if window[0] <= m <= window[1]),
        months=[
            schemas.MonthValue(month=m, value_cents=v)
            for m, v in sorted(by_month.items(), reverse=True)
        ],
        assets=[
            schemas.AssetValue(ticker=a, value_cents=v)
            for a, v in sorted(by_asset.items(), key=lambda item: (-item[1], item[0]))
        ],
    )


def sales(db: Session, owner: int | None) -> list[schemas.SalesMonth]:
    """Vendas por mês e classe. O preço médio é o de cada dono, como na carteira."""
    query = scoped(select(models.Transaction), models.Transaction, owner)
    grouped = defaultdict(list)
    classes = {}
    for t in db.scalars(query):
        grouped[(t.owner_id, t.wallet_id, t.asset_id)].append(_operation(t))
        classes[t.asset_id] = t.asset.asset_class

    totals: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    for (_, _, asset_id), operations in grouped.items():
        for sale in calculate_position(operations).sales:
            total = totals[(_month(sale.date), classes[asset_id])]
            total[0] += sale.proceeds_cents
            total[1] += sale.result_cents
    return [
        schemas.SalesMonth(month=m, asset_class=c, sold_cents=sold, result_cents=result)
        for (m, c), (sold, result) in sorted(totals.items(), reverse=True)
    ]
