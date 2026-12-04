from fastapi import APIRouter, HTTPException, Response

from app import schemas
from app.routers.deps import Db
from app.services import wallets

router = APIRouter(prefix="/api/wallets", tags=["carteiras"])


@router.get("", response_model=list[schemas.WalletOut])
def list_wallets(db: Db):
    return wallets.list_wallets(db)


@router.post("", response_model=schemas.WalletOut, status_code=201)
def create_wallet(data: schemas.WalletIn, db: Db):
    try:
        return wallets.create(db, data.name)
    except ValueError as failure:
        raise HTTPException(422, str(failure)) from failure


@router.put("/{wallet_id}", response_model=schemas.WalletOut)
def rename_wallet(wallet_id: int, data: schemas.WalletIn, db: Db):
    try:
        return wallets.rename(db, wallet_id, data.name)
    except ValueError as failure:
        raise HTTPException(422, str(failure)) from failure


@router.delete("/{wallet_id}", status_code=204)
def delete_wallet(wallet_id: int, db: Db):
    try:
        wallets.delete(db, wallet_id)
    except ValueError as failure:
        raise HTTPException(422, str(failure)) from failure
    return Response(status_code=204)
