"""Gravação e leitura do último preço de cada ativo."""

import datetime as dt

from sqlalchemy.orm import Session

from app import models
from app.services.quotes.base import Quote, QuoteProvider

# a brapi gratuita atualiza a cada 30 minutos: consultar antes disso só gasta cota
FRESH = dt.timedelta(minutes=30)
UNUSUAL_PERCENT = 10


def is_unusual(previous_cents: int, new_cents: int) -> bool:
    return abs(new_cents - previous_cents) * 100 > previous_cents * UNUSUAL_PERCENT


def save_quote(db: Session, asset_id: int, quote: Quote) -> models.PriceCache:
    """Preço digitado vale como conferido; automático com salto grande fica marcado."""
    current = db.get(models.PriceCache, asset_id)
    review = bool(
        current
        and quote.source != "manual"
        and (current.needs_review or is_unusual(current.price_cents, quote.price_cents))
    )
    if current is None:
        current = models.PriceCache(asset_id=asset_id)
        db.add(current)
    current.price_cents = quote.price_cents
    current.fetched_at = dt.datetime.now()
    current.market_at = quote.market_at
    current.source = quote.source
    current.needs_review = review
    return current


def is_fresh(cache: models.PriceCache | None) -> bool:
    return bool(cache and cache.source == "brapi" and dt.datetime.now() - cache.fetched_at < FRESH)


def reference(db: Session, provider: QuoteProvider, ticker: str, asset_id: int | None) -> Quote:
    cache = db.get(models.PriceCache, asset_id) if asset_id else None
    if is_fresh(cache):
        return Quote(cache.price_cents, cache.market_at or cache.fetched_at, cache.source)
    quote = provider.get(ticker)
    if asset_id:
        save_quote(db, asset_id, quote)
        db.commit()
    return quote
