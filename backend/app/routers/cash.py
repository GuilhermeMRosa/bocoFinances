from fastapi import APIRouter, Response
from sqlalchemy import select

from app import models, schemas
from app.routers.deps import Db, require
from app.services.portfolio import scoped_cash

router = APIRouter(prefix="/api/cash-movements", tags=["aportes"])


def _out(m: models.CashMovement) -> schemas.CashMovementOut:
    return schemas.CashMovementOut(
        id=m.id,
        owner_id=m.owner_id,
        owner_name=m.owner.name,
        date=m.date,
        kind=m.kind,
        amount_cents=m.amount_cents,
        shared=m.shared,
        pool_value_cents=m.pool_value_cents,
    )


@router.get("", response_model=list[schemas.CashMovementOut])
def list_movements(db: Db, owner: int | None = None):
    query = select(models.CashMovement).order_by(
        models.CashMovement.date.desc(), models.CashMovement.id.desc()
    )
    query = scoped_cash(query, owner)
    return [_out(m) for m in db.scalars(query)]


@router.post("", response_model=schemas.CashMovementOut, status_code=201)
def create_movement(data: schemas.CashMovementIn, db: Db):
    require(db, models.Owner, data.owner_id, "dono")
    movement = models.CashMovement(**data.model_dump())
    db.add(movement)
    db.commit()
    return _out(movement)


@router.delete("/{movement_id}", status_code=204)
def delete_movement(movement_id: int, db: Db):
    db.delete(require(db, models.CashMovement, movement_id, "aporte"))
    db.commit()
    return Response(status_code=204)
