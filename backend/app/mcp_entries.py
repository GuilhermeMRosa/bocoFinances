"""Ferramentas do MCP para criar, editar e apagar lançamentos e aportes."""

import datetime as dt
import re
from decimal import Decimal
from typing import Literal

from pydantic import ValidationError
from sqlalchemy import func, select

from app import models, schemas
from app.mcp_tools import tool
from app.services import entries, portfolio
from app.services.positions import CRYPTO_SCALE

MONEY = re.compile(r"^\d{1,9}([.,]\d{1,2})?$")
COIN = re.compile(r"^\d{1,7}([.,]\d{1,8})?$")

Classe = Literal["acao", "fii", "etf", "bdr", "cripto"]
Tipo = Literal["compra", "venda", "provento"]
TipoAporte = Literal["aporte", "retirada"]

CLASSES = {"acao": "stock", "fii": "fii", "etf": "etf", "bdr": "bdr", "cripto": "crypto"}
KINDS = {"compra": "buy", "venda": "sell", "provento": "dividend"}
CASH_KINDS = {"aporte": "deposit", "retirada": "withdrawal"}


def cents(text: str, field: str) -> int:
    value = text.strip()
    if not MONEY.match(value):
        raise ValueError(f"{field}: use reais sem separador de milhar, como 1234.56")
    return int(Decimal(value.replace(",", ".")) * 100)


def quantity(text: str, crypto: bool) -> int:
    value = text.strip()
    if crypto:
        if not COIN.match(value):
            raise ValueError("quantidade: use até 8 casas, como 0.00012345")
        return int(Decimal(value.replace(",", ".")) * CRYPTO_SCALE)
    if not value.isdigit():
        raise ValueError("quantidade: use um número inteiro")
    return int(value)


def day(text: str) -> dt.date:
    try:
        value = dt.date.fromisoformat(text.strip())
    except ValueError as error:
        raise ValueError("data: use o formato AAAA-MM-DD") from error
    if value > dt.date.today():
        raise ValueError("data no futuro")
    return value


def settlement(text: str) -> dt.date | None:
    """Pode estar no futuro: a liquidação vem depois da negociação."""
    if not text.strip():
        return None
    try:
        return dt.date.fromisoformat(text.strip())
    except ValueError as error:
        raise ValueError("liquidacao: use o formato AAAA-MM-DD") from error


def build[T](model: type[T], **values) -> T:
    try:
        return model(**values)
    except ValidationError as error:
        raise ValueError("; ".join(e["msg"] for e in error.errors())) from error


def register_entry_tools(server, session_factory, owner_filter) -> None:
    def owner_to_write(db, carteira: str) -> tuple[int | None, int]:
        """Devolve (pessoa, carteira conjunta) onde gravar."""
        if carteira.strip().lower() in ("", "todas"):
            raise ValueError("diga a carteira: o nome de uma conjunta ou de uma pessoa")
        found = owner_filter(db, carteira)
        return (None, -found) if found <= portfolio.JOINT else (found, 0)

    def shared_wallet(db, carteira: str) -> int:
        if not carteira.strip():
            return 0
        owner_id, wallet_id = owner_to_write(db, carteira)
        if owner_id is not None:
            raise ValueError(f"{carteira} é uma pessoa, não uma carteira conjunta")
        return wallet_id

    def person(db, name: str) -> int:
        owner = db.scalar(
            select(models.Owner).where(func.lower(models.Owner.name) == name.strip().lower())
        )
        if owner is None:
            names = ", ".join(db.scalars(select(models.Owner.name)))
            raise ValueError(f"pessoa não encontrada. Cadastradas: {names}")
        return owner.id

    @tool(server)
    def listar_lancamentos(carteira: str = "todas", ticker: str = "") -> list[dict]:
        """Compras, vendas e proventos, do mais recente ao mais antigo, com o id de cada um."""
        with session_factory() as db:
            query = select(models.Transaction).order_by(
                models.Transaction.date.desc(), models.Transaction.id.desc()
            )
            query = portfolio.scoped(query, models.Transaction, owner_filter(db, carteira))
            wanted = ticker.strip().upper()
            return [
                {"id": t.id, **entries.transaction_data(t)}
                for t in db.scalars(query)
                if not wanted or t.asset.ticker == wanted
            ]

    @tool(server)
    def registrar_lancamento(
        carteira: str,
        ticker: str,
        classe: Classe,
        tipo: Tipo,
        data: str,
        quantidade: str = "",
        preco: str = "",
        valor: str = "",
        taxas: str = "0",
        observacao: str = "",
        permitir_duplicado: bool = False,
        liquidacao: str = "",
    ) -> dict:
        """Cria um lançamento. carteira: conjunta ou nome da pessoa. data: AAAA-MM-DD.

        data é o dia da negociação. liquidacao é o dia em que o dinheiro se moveu: informe só
        se o usuário souber; sem ela o app estima dois dias úteis.

        Ações, FIIs, ETFs e BDRs: quantidade inteira e preco por unidade.
        Cripto: quantidade com até 8 casas e valor, que é o que virou moeda, SEM a taxa.
        Exemplo: saíram 25.00 no total com 0.25 de taxa dentro: valor=24.75, taxas=0.25.
        Provento: valor total recebido. A compra desconta o saldo; ela não cria aporte.
        """
        crypto = classe == "cripto"
        dividend = tipo == "provento"
        with session_factory() as db:
            owner_id, wallet_id = owner_to_write(db, carteira)
            item = build(
                schemas.TransactionIn,
                owner_id=owner_id,
                wallet_id=wallet_id,
                ticker=ticker,
                asset_class=CLASSES[classe],
                kind=KINDS[tipo],
                date=day(data),
                settlement_date=settlement(liquidacao),
                quantity=0 if dividend or not quantidade else quantity(quantidade, crypto),
                price_cents=cents(valor, "valor")
                if dividend
                else (cents(preco, "preco") if preco else 0),
                amount_cents=cents(valor, "valor") if crypto and valor and not dividend else None,
                fees_cents=cents(taxas or "0", "taxas"),
                notes=observacao,
            )
            same = (
                select(models.Transaction)
                .join(models.Asset)
                .where(
                    models.Asset.ticker == item.ticker,
                    models.Transaction.owner_id.is_(None)
                    if item.owner_id is None
                    else models.Transaction.owner_id == item.owner_id,
                    models.Transaction.wallet_id == item.wallet_id,
                    models.Transaction.kind == item.kind,
                    models.Transaction.date == item.date,
                    models.Transaction.quantity == item.quantity,
                    models.Transaction.price_cents == item.price_cents,
                )
            )
            if not permitir_duplicado and (found := db.scalar(same.limit(1))):
                raise ValueError(
                    f"já existe um lançamento igual (id {found.id}). Confirme com o usuário "
                    "e use permitir_duplicado=true se forem duas operações"
                )
            t = entries.create_transactions(db, [item], entries.MCP)[0]
            return {"id": t.id, **entries.transaction_data(t)}

    @tool(server)
    def editar_lancamento(
        id: int,
        carteira: str | None = None,
        ticker: str | None = None,
        classe: Classe | None = None,
        tipo: Tipo | None = None,
        data: str | None = None,
        quantidade: str | None = None,
        preco: str | None = None,
        valor: str | None = None,
        taxas: str | None = None,
        observacao: str | None = None,
        liquidacao: str | None = None,
    ) -> dict:
        """Edita um lançamento. Informe só o que muda. Em cripto, valor é sem a taxa.

        liquidacao: dia em que o dinheiro se moveu (AAAA-MM-DD). Texto vazio apaga.
        """
        with session_factory() as db:
            t = entries.require(db, models.Transaction, id, "lançamento")
            asset_class = CLASSES[classe] if classe else t.asset.asset_class
            kind = KINDS[tipo] if tipo else t.kind
            crypto = asset_class == "crypto"
            dividend = kind == "dividend"
            amount = t.amount_cents
            price = t.price_cents
            if preco:
                price, amount = cents(preco, "preco"), None
            if valor:
                if dividend:
                    price = cents(valor, "valor")
                elif crypto:
                    amount = cents(valor, "valor")
                else:
                    raise ValueError("fora de cripto e provento, edite o preco e não o valor")
            owner_id, wallet_id = (
                (t.owner_id, t.wallet_id) if carteira is None else owner_to_write(db, carteira)
            )
            item = build(
                schemas.TransactionIn,
                owner_id=owner_id,
                wallet_id=wallet_id,
                ticker=ticker or t.asset.ticker,
                asset_class=asset_class,
                kind=kind,
                date=day(data) if data else t.date,
                settlement_date=t.settlement_date if liquidacao is None else settlement(liquidacao),
                quantity=quantity(quantidade, crypto) if quantidade else t.quantity,
                price_cents=price,
                amount_cents=amount if crypto else None,
                fees_cents=t.fees_cents if taxas is None else cents(taxas or "0", "taxas"),
                notes=t.notes if observacao is None else observacao,
                reference_price_cents=t.reference_price_cents,
                reference_at=t.reference_at,
            )
            t = entries.update_transaction(db, id, item, entries.MCP)
            return {"id": t.id, **entries.transaction_data(t)}

    @tool(server)
    def apagar_lancamento(id: int) -> dict:
        """Apaga um lançamento. O conteúdo apagado continua visível no histórico."""
        with session_factory() as db:
            return {"apagado": entries.delete_transaction(db, id, entries.MCP)}

    @tool(server)
    def listar_aportes() -> list[dict]:
        """Aportes e retiradas, do mais recente ao mais antigo, com o id de cada um."""
        with session_factory() as db:
            query = select(models.CashMovement).order_by(
                models.CashMovement.date.desc(), models.CashMovement.id.desc()
            )
            return [{"id": m.id, **entries.movement_data(m)} for m in db.scalars(query)]

    @tool(server)
    def registrar_aporte(
        pessoa: str,
        valor: str,
        data: str,
        tipo: TipoAporte = "aporte",
        conjunto: bool = True,
        valor_carteira: str = "",
        permitir_duplicado: bool = False,
        carteira: str = "",
    ) -> dict:
        """Cria um aporte ou retirada. conjunto: vai para uma carteira conjunta.

        carteira: nome da conjunta; vazio é a primeira. Havendo mais de uma, confirme qual.

        valor_carteira: quanto a carteira conjunta valia antes, usado só no método de cotas.
        """
        with session_factory() as db:
            item = build(
                schemas.CashMovementIn,
                owner_id=person(db, pessoa),
                date=day(data),
                kind=CASH_KINDS[tipo],
                amount_cents=cents(valor, "valor"),
                shared=conjunto,
                wallet_id=shared_wallet(db, carteira) if conjunto else 0,
                pool_value_cents=cents(valor_carteira, "valor_carteira")
                if conjunto and valor_carteira
                else None,
            )
            same = select(models.CashMovement).filter_by(
                owner_id=item.owner_id,
                date=item.date,
                kind=item.kind,
                amount_cents=item.amount_cents,
                shared=item.shared,
                wallet_id=item.wallet_id,
            )
            if not permitir_duplicado and (found := db.scalar(same.limit(1))):
                raise ValueError(
                    f"já existe um registro igual (id {found.id}). Confirme com o usuário "
                    "e use permitir_duplicado=true se forem dois"
                )
            m = entries.create_movement(db, item, entries.MCP)
            return {"id": m.id, **entries.movement_data(m)}

    @tool(server)
    def editar_aporte(
        id: int,
        pessoa: str | None = None,
        valor: str | None = None,
        data: str | None = None,
        tipo: TipoAporte | None = None,
        conjunto: bool | None = None,
        valor_carteira: str | None = None,
        carteira: str | None = None,
    ) -> dict:
        """Edita um aporte ou retirada. Informe só o que muda."""
        with session_factory() as db:
            m = entries.require(db, models.CashMovement, id, "aporte")
            shared = m.shared if conjunto is None else conjunto
            pool = m.pool_value_cents
            if valor_carteira is not None:
                pool = cents(valor_carteira, "valor_carteira") if valor_carteira else None
            item = build(
                schemas.CashMovementIn,
                owner_id=person(db, pessoa) if pessoa else m.owner_id,
                date=day(data) if data else m.date,
                kind=CASH_KINDS[tipo] if tipo else m.kind,
                amount_cents=cents(valor, "valor") if valor else m.amount_cents,
                shared=shared,
                wallet_id=m.wallet_id if carteira is None else shared_wallet(db, carteira),
                pool_value_cents=pool if shared else None,
            )
            m = entries.update_movement(db, id, item, entries.MCP)
            return {"id": m.id, **entries.movement_data(m)}

    @tool(server)
    def apagar_aporte(id: int) -> dict:
        """Apaga um aporte ou retirada. O conteúdo apagado continua visível no histórico."""
        with session_factory() as db:
            return {"apagado": entries.delete_movement(db, id, entries.MCP)}

    @tool(server)
    def historico(limite: int = 20) -> list[dict]:
        """Últimas alterações feitas pelo site e pelo MCP, com o antes e o depois."""
        with session_factory() as db:
            query = (
                select(models.AuditLog)
                .order_by(models.AuditLog.id.desc())
                .limit(max(1, min(limite, 100)))
            )
            return [
                {
                    "quando": row.at.isoformat(timespec="minutes"),
                    "origem": row.origin,
                    "acao": row.action,
                    "o_que": row.summary,
                    "antes": row.before,
                    "depois": row.after,
                }
                for row in db.scalars(query)
            ]
