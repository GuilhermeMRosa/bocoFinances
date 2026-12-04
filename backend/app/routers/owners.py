from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

from app import models, schemas
from app.routers.deps import Db
from app.services.portfolio import RESERVED_NAMES, joint_name

router = APIRouter(prefix="/api/owners", tags=["donos"])


@router.get("", response_model=list[schemas.OwnerOut])
def list_owners(db: Db):
    return db.scalars(select(models.Owner).order_by(models.Owner.name)).all()


@router.post("", response_model=schemas.OwnerOut, status_code=201)
def create_owner(data: schemas.OwnerIn, db: Db):
    if data.name.casefold() in (*RESERVED_NAMES, joint_name(db).casefold()):
        raise HTTPException(409, "esse nome já é usado por uma carteira ou por um filtro")
    same_name = func.lower(models.Owner.name) == data.name.lower()
    if db.scalar(select(models.Owner).where(same_name)):
        raise HTTPException(409, "já existe um dono com esse nome")
    owner = models.Owner(name=data.name)
    db.add(owner)
    db.commit()
    return owner
