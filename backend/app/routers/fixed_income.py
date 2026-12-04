from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select

from app import models, schemas
from app.routers.deps import Db, require
from app.services.portfolio import owner_label, scoped
from app.services.wallets import require_wallet

router = APIRouter(prefix="/api/fixed-income", tags=["renda fixa"])


def _out(f: models.FixedIncome) -> schemas.FixedIncomeOut:
    return schemas.FixedIncomeOut(
        id=f.id,
        owner_id=f.owner_id,
        wallet_id=f.wallet_id,
        owner_name=owner_label(f),
        name=f.name,
        date=f.date,
        invested_cents=f.invested_cents,
        value_cents=f.value_cents,
    )


def _save(db: Db, f: models.FixedIncome, data: schemas.FixedIncomeIn):
    if data.owner_id is not None:
        require(db, models.Owner, data.owner_id, "dono")
    try:
        require_wallet(db, data.wallet_id)
    except ValueError as failure:
        raise HTTPException(422, str(failure)) from failure
    for field, value in data.model_dump().items():
        setattr(f, field, value)
    db.add(f)
    db.commit()
    return _out(f)


@router.get("", response_model=list[schemas.FixedIncomeOut])
def list_fixed(db: Db, owner: int | None = None):
    query = scoped(select(models.FixedIncome), models.FixedIncome, owner)
    return [_out(f) for f in db.scalars(query.order_by(models.FixedIncome.name))]


@router.post("", response_model=schemas.FixedIncomeOut, status_code=201)
def create_fixed(data: schemas.FixedIncomeIn, db: Db):
    return _save(db, models.FixedIncome(), data)


@router.put("/{item_id}", response_model=schemas.FixedIncomeOut)
def update_fixed(item_id: int, data: schemas.FixedIncomeIn, db: Db):
    return _save(db, require(db, models.FixedIncome, item_id, "aplicação"), data)


@router.delete("/{item_id}", status_code=204)
def delete_fixed(item_id: int, db: Db):
    db.delete(require(db, models.FixedIncome, item_id, "aplicação"))
    db.commit()
    return Response(status_code=204)
