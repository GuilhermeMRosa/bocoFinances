"""Cópia dos dados em CSV, no formato que a planilha em português abre direto."""

import csv
import io
import zipfile
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.services.entries import movement_data, transaction_data
from app.services.portfolio import JOINT_NAME


def _safe(value) -> str:
    """Texto começando como fórmula seria executado pela planilha."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def _csv(rows: Iterable[dict], columns: list[str]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";")
    writer.writerow(columns)
    for row in rows:
        writer.writerow([_safe(row[c]) for c in columns])
    return out.getvalue().encode("utf-8-sig")


def _money(cents: int) -> str:
    return f"{cents // 100},{cents % 100:02d}"


def build_zip(db: Session) -> bytes:
    transactions = db.scalars(
        select(models.Transaction).order_by(models.Transaction.date, models.Transaction.id)
    )
    movements = db.scalars(
        select(models.CashMovement).order_by(models.CashMovement.date, models.CashMovement.id)
    )
    fixed = db.scalars(select(models.FixedIncome).order_by(models.FixedIncome.id))
    files = {
        "lancamentos.csv": _csv(
            [transaction_data(t) | {"classe": t.asset.asset_class} for t in transactions],
            [
                "data",
                "liquidação",
                "carteira",
                "tipo",
                "ativo",
                "classe",
                "quantidade",
                "preço",
                "valor",
                "taxas",
                "observação",
            ],
        ),
        "aportes.csv": _csv(
            [movement_data(m) for m in movements],
            ["data", "pessoa", "tipo", "valor", "carteira conjunta", "valor da carteira antes"],
        ),
        "renda_fixa.csv": _csv(
            [
                {
                    "data": f.date.isoformat(),
                    "carteira": f.owner.name if f.owner else JOINT_NAME,
                    "nome": f.name,
                    "aplicado": _money(f.invested_cents),
                    "valor atual": _money(f.value_cents),
                }
                for f in fixed
            ],
            ["data", "carteira", "nome", "aplicado", "valor atual"],
        ),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()
