from typing import Annotated

from fastapi import APIRouter, Body, HTTPException, Response
from sqlalchemy import select

from app import models, schemas
from app.routers.deps import Db
from app.services import entries, importing
from app.services.importers.b3 import parse
from app.services.importers.xlsx import InvalidFile
from app.services.quote_store import save_quote
from app.services.quotes.base import Quote

router = APIRouter(prefix="/api/imports/b3", tags=["importação"])

MAX_UPLOAD = 5 * 1024 * 1024
Spreadsheet = Annotated[bytes, Body(media_type="application/octet-stream")]


@router.post("/preview", response_model=schemas.ImportPreview)
def preview(content: Spreadsheet, db: Db):
    """Lê o arquivo e devolve a prévia. Nada é gravado e o arquivo não é guardado."""
    if len(content) > MAX_UPLOAD:
        raise HTTPException(413, "arquivo grande demais")
    try:
        statement = parse(content)
    except InvalidFile as error:
        raise HTTPException(422, str(error)) from error
    return importing.preview(db, statement)


@router.post("/confirm", response_model=schemas.ImportResult)
def confirm(data: schemas.ImportConfirm, db: Db):
    known = set(db.scalars(select(models.Transaction.import_hash)))
    wanted = {item.hash: item for item in data.items if item.hash not in known}
    items = [
        schemas.TransactionIn(
            owner_id=data.owner_id,
            wallet_id=data.wallet_id,
            notes="importado da B3",
            **item.model_dump(exclude={"hash"}),
        )
        for item in wanted.values()
    ]
    if items:
        entries.create_transactions(db, items, entries.SITE, hashes=list(wanted))
    return schemas.ImportResult(created=len(items), skipped=len(data.items) - len(items))


@router.post("/link", status_code=204)
def link(data: schemas.ImportLink, db: Db):
    """Usa a linha da B3 só para completar um lançamento que já existia."""
    entries.link_statement_line(
        db,
        data.transaction_id,
        data.hash,
        entries.SITE,
        data.settlement_date,
        data.date,
        data.price_cents,
    )
    return Response(status_code=204)


@router.post("/quotes", response_model=schemas.ImportResult)
def closing_prices(data: schemas.ClosingPrices, db: Db):
    created = 0
    for item in data.items:
        asset = db.scalar(select(models.Asset).filter_by(ticker=item.ticker))
        if asset is not None:
            save_quote(db, asset.id, Quote(item.price_cents, None, "B3 fechamento"))
            created += 1
    db.commit()
    return schemas.ImportResult(created=created, skipped=len(data.items) - created)
