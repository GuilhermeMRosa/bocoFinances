from fastapi import APIRouter, Response
from sqlalchemy import select

from app import models, schemas
from app.routers.deps import Db
from app.services import entries
from app.services.portfolio import owner_label, scoped
from app.services.settlement import settlement_of

router = APIRouter(prefix="/api/transactions", tags=["lançamentos"])


def _out(t: models.Transaction) -> schemas.TransactionOut:
    expected, estimated = settlement_of(t.kind, t.asset.asset_class, t.date, t.settlement_date)
    return schemas.TransactionOut(
        settlement_date=t.settlement_date,
        expected_settlement=expected,
        settlement_estimated=estimated,
        id=t.id,
        owner_id=t.owner_id,
        wallet_id=t.wallet_id,
        owner_name=owner_label(t),
        ticker=t.asset.ticker,
        asset_class=t.asset.asset_class,
        kind=t.kind,
        date=t.date,
        quantity=t.quantity,
        price_cents=t.price_cents,
        amount_cents=t.amount_cents,
        fees_cents=t.fees_cents,
        notes=t.notes,
        reference_price_cents=t.reference_price_cents,
        reference_at=t.reference_at,
    )


@router.get("", response_model=list[schemas.TransactionOut])
def list_transactions(db: Db, owner: int | None = None):
    query = select(models.Transaction).order_by(
        models.Transaction.date.desc(), models.Transaction.id.desc()
    )
    query = scoped(query, models.Transaction, owner)
    return [_out(t) for t in db.scalars(query)]


@router.post("", response_model=schemas.TransactionOut, status_code=201)
def create_transaction(data: schemas.TransactionIn, db: Db):
    return _out(entries.create_transactions(db, [data], entries.SITE)[0])


@router.post("/batch", response_model=list[schemas.TransactionOut], status_code=201)
def create_batch(data: schemas.BatchIn, db: Db):
    items = [
        schemas.TransactionIn(
            kind="buy", date=data.date, wallet_id=data.wallet_id, **item.model_dump()
        )
        for item in data.items
    ]
    return [_out(t) for t in entries.create_transactions(db, items, entries.SITE)]


@router.put("/{transaction_id}", response_model=schemas.TransactionOut)
def update_transaction(transaction_id: int, data: schemas.TransactionIn, db: Db):
    return _out(entries.update_transaction(db, transaction_id, data, entries.SITE))


@router.delete("/{transaction_id}", status_code=204)
def delete_transaction(transaction_id: int, db: Db):
    entries.delete_transaction(db, transaction_id, entries.SITE)
    return Response(status_code=204)
