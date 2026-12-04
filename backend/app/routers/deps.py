from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import Base, get_db

Db = Annotated[Session, Depends(get_db)]


def require[T: Base](db: Session, model: type[T], key: int, label: str) -> T:
    found = db.get(model, key)
    if found is None:
        raise HTTPException(404, f"{label} não encontrado")
    return found
