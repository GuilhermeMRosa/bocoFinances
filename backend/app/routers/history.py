from fastapi import APIRouter, Query
from sqlalchemy import select

from app import models, schemas
from app.routers.deps import Db

router = APIRouter(prefix="/api/history", tags=["histórico"])


@router.get("", response_model=list[schemas.HistoryOut])
def list_history(db: Db, limit: int = Query(100, ge=1, le=500)):
    query = select(models.AuditLog).order_by(models.AuditLog.id.desc()).limit(limit)
    return db.scalars(query).all()
