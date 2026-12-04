"""Compara o que veio da B3 com o que já está no app, sem gravar nada."""

import datetime as dt

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.services import portfolio
from app.services.entries import KINDS, money
from app.services.importers.b3 import Movement, Statement
from app.services.settlement import estimated_trade, settlement_of

# a liquidação vem depois da compra, e datas digitadas de memória variam
TRADE_WINDOW = dt.timedelta(days=15)
INCOME_WINDOW = dt.timedelta(days=7)
LONGEST_SETTLEMENT = 6  # dias corridos, contando fim de semana e feriado


def _same_values(m: Movement, t: models.Transaction) -> bool:
    if t.asset.ticker != m.ticker or t.kind != m.kind or t.price_cents != m.price_cents:
        return False
    return m.kind == "dividend" or t.quantity == m.quantity


def _same_operation(m: Movement, t: models.Transaction) -> bool:
    """Mesmos valores e datas compatíveis, mesmo que tenha vindo de outra planilha."""
    if not _same_values(m, t):
        return False
    if m.trade is None:
        due, _ = settlement_of(t.kind, t.asset.asset_class, t.date, t.settlement_date)
        return due == m.settlement
    if t.date == m.trade:
        return True
    if m.kind == "dividend" or not (t.import_hash and t.settlement_date):
        return False
    # veio da movimentação com a negociação estimada errada, por causa de feriado
    return 0 <= (t.settlement_date - m.trade).days <= LONGEST_SETTLEMENT


def _day(m: Movement) -> dt.date:
    return m.trade or estimated_trade(m.settlement)


def _similar(m: Movement, t: models.Transaction) -> bool:
    if t.import_hash or t.asset.ticker != m.ticker or t.kind != m.kind:
        return False
    if m.kind == "dividend":
        return t.price_cents == m.price_cents and abs(t.date - m.trade) <= INCOME_WINDOW
    return t.quantity == m.quantity and abs(t.date - _day(m)) <= TRADE_WINDOW


def _difference(m: Movement, t: models.Transaction) -> str:
    owner = t.owner.name if t.owner else portfolio.JOINT_NAME
    text = f"parece com {KINDS[t.kind]} de {t.date:%d/%m/%Y} já no app ({owner})"
    if t.price_cents != m.price_cents:
        text += f", preço no app {money(t.price_cents)} e na B3 {money(m.price_cents)}"
    return text


def _movement_rows(db: Session, statement: Statement) -> list[schemas.ImportRow]:
    existing = list(db.scalars(select(models.Transaction)))
    imported = {t.import_hash for t in existing if t.import_hash}
    classes = {a.ticker: a.asset_class for a in db.scalars(select(models.Asset))}
    movements = sorted(statement.movements, key=lambda m: m.settlement or m.trade)
    used = {t.id for t in existing if t.import_hash in {m.hash for m in movements}}

    # primeiro quem bate exatamente, para um parecido não tomar o lugar
    found: dict[str, tuple[bool, models.Transaction]] = {}
    for exact, test in ((True, _same_operation), (False, _similar)):
        for m in movements:
            if m.hash in imported or m.hash in found:
                continue
            candidates = [t for t in existing if t.id not in used and test(m, t)]
            if candidates:
                best = min(candidates, key=lambda t: abs(t.date - _day(m)))
                used.add(best.id)
                found[m.hash] = (exact, best)

    rows = []
    for m in movements:
        status, detail, match_id = "new", m.note, None
        if m.hash in imported:
            status, detail = "imported", "já importada"
        elif m.hash in found:
            exact, t = found[m.hash]
            if exact and t.import_hash:
                status, detail = "imported", "já está no app, vinda de outra planilha"
            else:
                status, match_id = "similar", t.id
                detail = "mesmos dados já no app" if exact else _difference(m, t)
        rows.append(
            schemas.ImportRow(
                hash=m.hash,
                date=_day(m),
                date_estimated=m.trade is None,
                settlement_date=m.settlement,
                match_id=match_id,
                kind=m.kind,
                ticker=m.ticker,
                asset_class=classes.get(m.ticker, m.asset_class),
                quantity=m.quantity,
                price_cents=m.price_cents,
                status=status,
                detail=detail,
            )
        )
    return rows


def _holding_rows(db: Session, statement: Statement) -> list[schemas.HoldingRow]:
    mine = {p.ticker: p for p in portfolio.list_positions(db, None) if p.asset_class != "crypto"}
    theirs: dict[str, tuple] = {}
    for h in statement.holdings:
        quantity, _ = theirs.get(h.ticker, (0, 0))
        theirs[h.ticker] = (quantity + h.quantity, h.close_cents)
    rows = []
    for ticker in sorted(set(mine) | set(theirs)):
        quantity, close = theirs.get(ticker, (0, None))
        held = mine[ticker].quantity if ticker in mine else 0
        rows.append(
            schemas.HoldingRow(
                ticker=ticker,
                b3_quantity=float(quantity),
                app_quantity=held,
                close_cents=close,
                matches=quantity == held,
            )
        )
    return rows


def preview(db: Session, statement: Statement) -> schemas.ImportPreview:
    fixed = db.scalars(select(models.FixedIncome)).all()
    return schemas.ImportPreview(
        kind=statement.kind,
        movements=_movement_rows(db, statement) if statement.movements else [],
        upcoming=[
            schemas.UpcomingRow(
                ticker=u.ticker, label=u.label, date=u.date, value_cents=u.value_cents
            )
            for u in statement.upcoming
        ],
        holdings=_holding_rows(db, statement) if statement.kind == "position" else [],
        bonds=[
            schemas.BondRow(code=b.code, name=b.name, value_cents=b.value_cents)
            for b in statement.bonds
        ],
        app_fixed_cents=sum(f.value_cents for f in fixed),
        ignored=statement.ignored,
    )
