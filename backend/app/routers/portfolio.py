from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select

from app import models, schemas
from app.routers.deps import Db, require
from app.services import portfolio, shares
from app.services.quote_store import save_quote
from app.services.quotes.base import Quote

router = APIRouter(prefix="/api", tags=["carteira"])


@router.get("/assets", response_model=list[schemas.AssetOut])
def list_assets(db: Db):
    return db.scalars(select(models.Asset).order_by(models.Asset.ticker)).all()


@router.put("/assets/{asset_id}/quote", status_code=204)
def set_manual_quote(asset_id: int, data: schemas.QuoteIn, db: Db):
    require(db, models.Asset, asset_id, "ativo")
    save_quote(db, asset_id, Quote(data.price_cents, None, "manual"))
    db.commit()
    return Response(status_code=204)


@router.get("/positions", response_model=list[schemas.PositionOut])
def positions(db: Db, owner: int | None = None):
    return portfolio.list_positions(db, owner)


@router.get("/summary", response_model=schemas.SummaryOut)
def summary(db: Db, owner: int | None = None):
    return portfolio.summarize(db, owner)


@router.get("/shares", response_model=schemas.SharesOut)
def pool_shares(db: Db):
    return shares.split_pool(db)


@router.get("/joint-wallet", response_model=schemas.JointWallet)
def read_joint(db: Db):
    return schemas.JointWallet(name=portfolio.joint_name(db))


@router.put("/joint-wallet", response_model=schemas.JointWallet)
def rename_joint(data: schemas.JointWallet, db: Db):
    try:
        return schemas.JointWallet(name=portfolio.rename_joint(db, data.name))
    except ValueError as failure:
        raise HTTPException(422, str(failure)) from failure


@router.put("/shares/division", response_model=schemas.SharesOut)
def update_division(data: schemas.DivisionIn, db: Db):
    try:
        shares.set_division(db, data)
    except ValueError as failure:
        raise HTTPException(422, str(failure)) from failure
    return shares.split_pool(db)
