from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.routers.deps import Db, require
from app.services.portfolio import JOINT_NAME, check_history, scoped
from app.services.positions import InsufficientQuantity

router = APIRouter(prefix="/api/transactions", tags=["lançamentos"])


def _out(t: models.Transaction) -> schemas.TransactionOut:
    return schemas.TransactionOut(
        id=t.id,
        owner_id=t.owner_id,
        owner_name=t.owner.name if t.owner else JOINT_NAME,
        ticker=t.asset.ticker,
        asset_class=t.asset.asset_class,
        kind=t.kind,
        date=t.date,
        quantity=t.quantity,
        price_cents=t.price_cents,
        fees_cents=t.fees_cents,
        notes=t.notes,
        reference_price_cents=t.reference_price_cents,
        reference_at=t.reference_at,
    )


def _asset(db: Session, ticker: str, asset_class: str) -> models.Asset:
    asset = db.scalar(select(models.Asset).filter_by(ticker=ticker))
    if asset is None:
        asset = models.Asset(ticker=ticker, asset_class=asset_class)
        db.add(asset)
    asset.asset_class = asset_class  # o último lançamento corrige a classe
    db.flush()
    return asset


def _commit_if_consistent(db: Session, *pairs: tuple[int | None, int]) -> None:
    db.flush()
    try:
        for owner_id, asset_id in set(pairs):
            check_history(db, owner_id, asset_id)
    except InsufficientQuantity as error:
        db.rollback()
        raise HTTPException(422, f"posição insuficiente: {error}") from error
    db.commit()


def _fill(db: Session, t: models.Transaction, data: schemas.TransactionIn) -> None:
    if data.owner_id is not None:
        require(db, models.Owner, data.owner_id, "dono")
    t.asset = _asset(db, data.ticker, data.asset_class)
    for field, value in data.model_dump(exclude={"ticker", "asset_class"}).items():
        setattr(t, field, value)


@router.get("", response_model=list[schemas.TransactionOut])
def list_transactions(db: Db, owner: int | None = None):
    query = select(models.Transaction).order_by(
        models.Transaction.date.desc(), models.Transaction.id.desc()
    )
    query = scoped(query, models.Transaction, owner)
    return [_out(t) for t in db.scalars(query)]


@router.post("", response_model=schemas.TransactionOut, status_code=201)
def create_transaction(data: schemas.TransactionIn, db: Db):
    t = models.Transaction()
    _fill(db, t, data)
    db.add(t)
    db.flush()
    _commit_if_consistent(db, (t.owner_id, t.asset.id))
    return _out(t)


@router.post("/batch", response_model=list[schemas.TransactionOut], status_code=201)
def create_batch(data: schemas.BatchIn, db: Db):
    created = []
    for item in data.items:
        t = models.Transaction()
        _fill(db, t, schemas.TransactionIn(kind="buy", date=data.date, **item.model_dump()))
        db.add(t)
        db.flush()
        created.append(t)
    _commit_if_consistent(db, *((None, t.asset.id) for t in created))
    return [_out(t) for t in created]


@router.put("/{transaction_id}", response_model=schemas.TransactionOut)
def update_transaction(transaction_id: int, data: schemas.TransactionIn, db: Db):
    t = require(db, models.Transaction, transaction_id, "lançamento")
    before = (t.owner_id, t.asset_id)
    _fill(db, t, data)
    db.flush()
    _commit_if_consistent(db, before, (t.owner_id, t.asset.id))
    return _out(t)


@router.delete("/{transaction_id}", status_code=204)
def delete_transaction(transaction_id: int, db: Db):
    t = require(db, models.Transaction, transaction_id, "lançamento")
    pair = (t.owner_id, t.asset_id)
    db.delete(t)
    _commit_if_consistent(db, pair)
    return Response(status_code=204)
