import asyncio

import pytest
from mcp import Client

from app import models
from app.mcp_server import create_server


@pytest.fixture
def server(factory):
    with factory() as db:
        asset = models.Asset(ticker="ABCD3", asset_class="stock")
        db.add(asset)
        db.flush()
        db.add(
            models.Transaction(
                asset_id=asset.id,
                kind="buy",
                date=__import__("datetime").date(2026, 1, 2),
                quantity=10,
                price_cents=1000,
            )
        )
        db.commit()
    return create_server(factory)


def call(server, name, **arguments):
    async def run():
        async with Client(server) as client:
            return await client.call_tool(name, arguments)

    return asyncio.run(run())


def test_ferramentas_expostas(server):
    async def run():
        async with Client(server) as client:
            return await client.list_tools()

    names = {t.name for t in asyncio.run(run()).tools}

    assert names == {
        "consultar_carteira",
        "listar_carteiras",
        "listar_ativos",
        "registrar_cotacao",
        "resumo_do_dia",
        "listar_lancamentos",
        "registrar_lancamento",
        "editar_lancamento",
        "apagar_lancamento",
        "listar_aportes",
        "registrar_aporte",
        "editar_aporte",
        "apagar_aporte",
        "historico",
    }


def test_grava_cotacao_com_fonte_e_marca_salto(server, factory):
    call(server, "registrar_cotacao", ticker="abcd3f", preco="10,50", fonte="site A")
    result = call(server, "registrar_cotacao", ticker="ABCD3", preco="20.00", fonte="site B")

    assert "variação" in result.content[0].text
    with factory() as db:
        cache = db.get(models.PriceCache, 1)
        assert (cache.price_cents, cache.source, cache.needs_review) == (
            2000,
            "claude: site B",
            True,
        )


@pytest.mark.parametrize(
    "arguments",
    [
        {"ticker": "ZZZZ3", "preco": "1.00", "fonte": "x"},
        {"ticker": "ABCD3", "preco": "1.234,56", "fonte": "x"},
        {"ticker": "ABCD3", "preco": "0", "fonte": "x"},
        {"ticker": "ABCD3", "preco": "1.00", "fonte": " "},
    ],
)
def test_recusa_cotacao_invalida(server, factory, arguments):
    assert call(server, "registrar_cotacao", **arguments).is_error
    with factory() as db:
        assert db.get(models.PriceCache, 1) is None
