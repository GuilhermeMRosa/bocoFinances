"""Negociação e liquidação: na B3, o dinheiro muda de mão dois dias úteis depois.

A estimativa pula só fins de semana. Feriado atrasa a liquidação: vale a data informada.
"""

import datetime as dt

BUSINESS_DAYS = 2


def _shift(day: dt.date, step: int, count: int) -> dt.date:
    while count:
        day += dt.timedelta(days=step)
        if day.weekday() < 5:
            count -= 1
    return day


def expected_settlement(trade: dt.date) -> dt.date:
    return _shift(trade, 1, BUSINESS_DAYS)


def estimated_trade(settlement: dt.date) -> dt.date:
    return _shift(settlement, -1, BUSINESS_DAYS)


def settlement_of(kind: str, asset_class: str, trade: dt.date, informed: dt.date | None):
    """Data em que o dinheiro se move e se ela é estimativa. Sem data quando não se aplica."""
    if informed:
        return informed, False
    if kind == "dividend" or asset_class == "crypto":
        return None, False
    return expected_settlement(trade), True
