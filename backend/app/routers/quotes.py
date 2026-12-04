import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app import models, schemas
from app.config import settings
from app.routers.deps import Db
from app.services import portfolio, quote_store
from app.services.quotes.base import QuoteError, QuoteProvider
from app.services.quotes.brapi import BrapiProvider

router = APIRouter(prefix="/api", tags=["cotações"])


def get_provider() -> QuoteProvider:
    return BrapiProvider(settings.brapi_token)


Provider = Annotated[QuoteProvider, Depends(get_provider)]


@router.get("/quotes/reference", response_model=schemas.ReferenceOut)
def reference_quote(ticker: str, db: Db, provider: Provider):
    try:
        ticker = schemas.normalize_ticker(ticker)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    asset = db.scalar(select(models.Asset).filter_by(ticker=ticker))
    try:
        quote = quote_store.reference(db, provider, ticker, asset.id if asset else None)
    except QuoteError as error:
        raise HTTPException(503, str(error)) from error
    return schemas.ReferenceOut(
        price_cents=quote.price_cents,
        at=quote.market_at or dt.datetime.now(),
        source=quote.source,
    )


@router.post("/quotes/refresh", response_model=schemas.RefreshOut)
def refresh_quotes(db: Db, provider: Provider):
    result = schemas.RefreshOut(updated=[], recent=[], failed=[])
    stopped = ""
    for position in portfolio.list_positions(db, None):
        if quote_store.is_fresh(db.get(models.PriceCache, position.asset_id)):
            result.recent.append(position.ticker)
            continue
        if position.asset_class == "crypto":
            reason = "cripto não é consultada na brapi: digite ou peça ao Claude pelo MCP"
            result.failed.append(schemas.RefreshFailure(ticker=position.ticker, error=reason))
            continue
        error = stopped
        if not error:
            try:
                quote_store.save_quote(db, position.asset_id, provider.get(position.ticker))
                db.commit()
                result.updated.append(position.ticker)
                continue
            except QuoteError as failure:
                error = str(failure)
                stopped = error if failure.stop else ""
        result.failed.append(schemas.RefreshFailure(ticker=position.ticker, error=error))
    return result


def _settings(db: Db) -> models.AppSettings:
    row = db.get(models.AppSettings, 1)
    if row is None:
        row = models.AppSettings(id=1, price_warning_percent=3)
        db.add(row)
        db.commit()
    return row


def _settings_out(row: models.AppSettings) -> schemas.SettingsOut:
    return schemas.SettingsOut(
        price_warning_percent=row.price_warning_percent,
        brapi_configured=bool(settings.brapi_token),
    )


@router.get("/settings", response_model=schemas.SettingsOut)
def read_settings(db: Db):
    return _settings_out(_settings(db))


@router.put("/settings", response_model=schemas.SettingsOut)
def update_settings(data: schemas.SettingsIn, db: Db):
    row = _settings(db)
    row.price_warning_percent = data.price_warning_percent
    db.commit()
    return _settings_out(row)
