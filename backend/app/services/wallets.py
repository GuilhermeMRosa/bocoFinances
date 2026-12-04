"""Carteiras conjuntas. A primeira tem id 0 e existe mesmo antes de ter linha no banco."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models

FIRST = 0
DEFAULT_NAME = "Conjunta"  # nome da primeira até o usuário trocar
RESERVED_NAMES = ("conjunta", "todos", "todas")


def list_wallets(db: Session) -> list[models.Wallet]:
    rows = list(db.scalars(select(models.Wallet).order_by(models.Wallet.id)))
    if not rows or rows[0].id != FIRST:
        rows.insert(0, models.Wallet(id=FIRST, name=DEFAULT_NAME, split_method="proportion"))
    return rows


def find(db: Session, wallet_id: int) -> models.Wallet | None:
    with db.no_autoflush:
        row = db.get(models.Wallet, wallet_id)
    if row is None and wallet_id == FIRST:
        return models.Wallet(id=FIRST, name=DEFAULT_NAME, split_method="proportion")
    return row


def require_wallet(db: Session, wallet_id: int) -> models.Wallet:
    """Levanta ValueError se a carteira não existe."""
    wallet = find(db, wallet_id)
    if wallet is None:
        raise ValueError("carteira não encontrada")
    return wallet


def name_of(db: Session, wallet_id: int) -> str:
    wallet = find(db, wallet_id)
    return wallet.name if wallet else DEFAULT_NAME


def stored(db: Session, wallet_id: int) -> models.Wallet:
    """A carteira como linha do banco, pronta para receber alteração."""
    wallet = require_wallet(db, wallet_id)
    if wallet not in db:
        db.add(wallet)
    return wallet


def _check_name(db: Session, name: str, wallet_id: int | None) -> None:
    folded = name.casefold()
    taken = [o.casefold() for o in db.scalars(select(models.Owner.name))]
    taken += [w.name.casefold() for w in list_wallets(db) if w.id != wallet_id]
    reserved = folded in RESERVED_NAMES and not (
        wallet_id == FIRST and folded == DEFAULT_NAME.casefold()
    )
    if reserved or folded in taken:
        raise ValueError("esse nome já é usado por uma pessoa, uma carteira ou um filtro")


def name_taken(db: Session, name: str) -> bool:
    folded = name.casefold()
    return folded in RESERVED_NAMES or folded in [w.name.casefold() for w in list_wallets(db)]


def create(db: Session, name: str) -> models.Wallet:
    _check_name(db, name, None)
    stored(db, FIRST)
    db.flush()
    highest = db.scalar(select(func.max(models.Wallet.id))) or FIRST
    wallet = models.Wallet(id=highest + 1, name=name)
    db.add(wallet)
    db.commit()
    return wallet


def rename(db: Session, wallet_id: int, name: str) -> models.Wallet:
    require_wallet(db, wallet_id)
    _check_name(db, name, wallet_id)
    wallet = stored(db, wallet_id)
    wallet.name = name
    db.commit()
    return wallet


def delete(db: Session, wallet_id: int) -> None:
    """Só apaga carteira vazia, para nenhum lançamento ficar órfão."""
    wallet = require_wallet(db, wallet_id)
    if wallet_id == FIRST:
        raise ValueError("a primeira carteira não pode ser apagada")
    for model in (models.Transaction, models.CashMovement, models.FixedIncome):
        if db.scalar(select(model.id).where(model.wallet_id == wallet_id).limit(1)) is not None:
            raise ValueError("a carteira tem lançamentos, aportes ou aplicações")
    for member in db.scalars(select(models.WalletMember).filter_by(wallet_id=wallet_id)):
        db.delete(member)
    db.flush()
    db.delete(wallet)
    db.commit()
