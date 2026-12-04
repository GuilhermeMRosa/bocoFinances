"""Servidor MCP: o Claude consulta a carteira, grava cotações e mantém os registros.

Tudo o que for criado, editado ou apagado aqui fica no histórico do site.
Rodar: python -m app.mcp_server
"""

import datetime as dt
import re
from decimal import Decimal

from mcp.server.mcpserver import MCPServer
from sqlalchemy import func, select

from app import models, schemas
from app.db import SessionLocal
from app.mcp_entries import register_entry_tools
from app.mcp_tools import tool
from app.services import entries, portfolio, wallets
from app.services.positions import format_quantity
from app.services.quote_store import UNUSUAL_PERCENT, save_quote
from app.services.quotes.base import Quote

PRICE = re.compile(r"^\d{1,9}([.,]\d{1,2})?$")
STALE = dt.timedelta(days=1)


def reais(cents: int | None) -> str | None:
    return None if cents is None else f"{Decimal(cents) / 100:.2f}"


def _owner_filter(db, carteira: str) -> int | None:
    """Nome para o filtro "owner": pessoa é positivo, carteira conjunta é zero ou negativo."""
    name = carteira.strip().lower()
    if name in ("", "todas"):
        return None
    if name == "conjunta":
        return portfolio.JOINT
    found = wallets.list_wallets(db)
    for wallet in found:
        if wallet.name.lower() == name:
            return -wallet.id
    owner = db.scalar(select(models.Owner).where(func.lower(models.Owner.name) == name))
    if owner is None:
        names = ", ".join(w.name for w in found)
        raise ValueError(f"carteira não encontrada: use todas, uma conjunta ({names}) ou pessoa")
    return owner.id


def _position(p: schemas.PositionOut) -> dict:
    return {
        "ticker": p.ticker,
        "classe": p.asset_class,
        "quantidade": p.quantity
        if p.asset_class != "crypto"
        else format_quantity(p.quantity, portfolio.scale_of(p.asset_class)),
        "preco_medio": reais(p.average_price_cents),
        "custo": reais(p.cost_cents),
        "cotacao": reais(p.quote_cents),
        "cotacao_gravada_em": p.quote_at.isoformat(timespec="minutes") if p.quote_at else None,
        "fonte": p.quote_source,
        "conferir_cotacao": p.quote_needs_review,
        "valor_atual": reais(p.value_cents),
        "resultado_em_aberto": reais(p.unrealized_cents),
    }


def _totals(s: schemas.SummaryOut) -> dict:
    return {
        "valor": reais(s.value_cents),
        "custo": reais(s.cost_cents),
        "resultado_em_aberto": reais(s.unrealized_cents),
        "resultado_realizado": reais(s.realized_cents),
        "proventos": reais(s.dividends_cents),
        "aportado": reais(s.contributed_cents),
        "saldo_em_conta": reais(s.cash_cents),
        "ativos_sem_cotacao": s.missing_quotes,
    }


def create_server(session_factory=SessionLocal) -> MCPServer:
    server = MCPServer(
        "bocoFinances",
        instructions=(
            "Carteira de investimentos local. Valores em reais. Para atualizar preços, "
            "liste os ativos, pesquise o preço atual em uma fonte confiável e grave com "
            "registrar_cotacao, informando a fonte. Nunca invente um preço: se não achar, diga. "
            "Crie, edite ou apague lançamentos e aportes só quando o usuário pedir. Se faltar a "
            "carteira, o valor ou a data, pergunte. Se estimar algum dado, escreva isso na "
            "observação e avise o usuário. Antes de editar ou apagar, liste para pegar o id certo."
        ),
    )

    @tool(server)
    def consultar_carteira(carteira: str = "todas") -> dict:
        """Totais e posições. carteira: todas, o nome de uma carteira conjunta ou de uma pessoa."""
        with session_factory() as db:
            owner = _owner_filter(db, carteira)
            return {
                "totais": _totals(portfolio.summarize(db, owner)),
                "posicoes": [_position(p) for p in portfolio.list_positions(db, owner)],
            }

    @tool(server)
    def listar_carteiras() -> list[str]:
        """Nomes das carteiras conjuntas. A primeira também atende por "conjunta"."""
        with session_factory() as db:
            return [w.name for w in wallets.list_wallets(db)]

    @tool(server)
    def listar_ativos() -> list[dict]:
        """Ativos com posição aberta e a última cotação gravada de cada um."""
        with session_factory() as db:
            return [_position(p) for p in portfolio.list_positions(db, None)]

    @tool(server)
    def registrar_cotacao(ticker: str, preco: str, fonte: str) -> dict:
        """Grava o preço atual de um ativo. preco em reais, como 10.50. fonte: site consultado."""
        if not PRICE.match(preco.strip()):
            raise ValueError("preco deve ser um número em reais com até 2 casas, como 10.50")
        cents = int(Decimal(preco.strip().replace(",", ".")) * 100)
        if cents <= 0:
            raise ValueError("preco deve ser maior que zero")
        if not fonte.strip():
            raise ValueError("informe a fonte do preço")
        with session_factory() as db:
            symbol = ticker.strip().upper()
            asset = db.scalar(select(models.Asset).filter_by(ticker=symbol))
            if asset is None:
                symbol = schemas.normalize_ticker(ticker, crypto=True)
                if match := schemas.FRACTIONAL.match(symbol):
                    symbol = match.group(1)
                asset = db.scalar(select(models.Asset).filter_by(ticker=symbol))
            if asset is None:
                raise ValueError(f"{symbol} não está na carteira")
            previous = db.get(models.PriceCache, asset.id)
            before = previous.price_cents if previous else None
            saved = save_quote(db, asset.id, Quote(cents, None, f"claude: {fonte.strip()}"[:120]))
            entries.log(
                db,
                entries.MCP,
                "editar",
                "cotação",
                asset.id,
                f"cotação de {symbol}: {entries.money(cents)} ({fonte.strip()})",
                None if before is None else {"preço": entries.money(before)},
                {"preço": entries.money(cents)},
            )
            db.commit()
            result = {"ticker": symbol, "anterior": reais(before), "novo": reais(cents)}
            if saved.needs_review:
                result["aviso"] = (
                    f"variação acima de {UNUSUAL_PERCENT}%: marcada para o usuário conferir"
                )
            return result

    @tool(server)
    def resumo_do_dia() -> dict:
        """Totais de hoje, cotações antigas ou ausentes e as marcadas para conferência."""
        with session_factory() as db:
            positions = portfolio.list_positions(db, None)
            limit = dt.datetime.now() - STALE
            return {
                "data": dt.date.today().isoformat(),
                "totais": _totals(portfolio.summarize(db, None)),
                "sem_cotacao": [p.ticker for p in positions if p.quote_at is None],
                "cotacao_antiga": [
                    p.ticker for p in positions if p.quote_at and p.quote_at < limit
                ],
                "conferir": [p.ticker for p in positions if p.quote_needs_review],
            }

    register_entry_tools(server, session_factory, _owner_filter)
    return server


if __name__ == "__main__":
    create_server().run()
