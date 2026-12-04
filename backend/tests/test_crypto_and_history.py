import datetime as dt

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import models
from app.db import get_db
from app.main import app
from app.mcp_server import create_server
from tests.test_mcp import call

BITCOIN = {
    "carteira": "conjunta",
    "ticker": "btc",
    "classe": "cripto",
    "tipo": "compra",
    "data": "2026-01-05",
    "quantidade": "0.00008000",
    "valor": "24.75",
    "taxas": "0.25",
}


@pytest.fixture
def server(factory):
    with factory() as db:
        db.add(models.Owner(name="Ana"))
        db.commit()
    return create_server(factory)


@pytest.fixture
def client(factory):
    def override():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def logs(factory):
    with factory() as db:
        return [
            (row.origin, row.action, row.entity)
            for row in db.scalars(select(models.AuditLog).order_by(models.AuditLog.id))
        ]


def test_compra_de_cripto_desconta_exatamente_o_total_pago(server, client):
    assert not call(server, "registrar_lancamento", **BITCOIN).is_error

    summary = client.get("/api/summary").json()
    position = client.get("/api/positions").json()[0]

    assert summary["cash_cents"] == -2500
    assert (position["ticker"], position["quantity"], position["cost_cents"]) == ("BTC", 8000, 2500)
    assert position["average_price_cents"] == 31_250_000


def test_cotacao_de_cripto_vale_pela_fracao(server, client):
    call(server, "registrar_lancamento", **BITCOIN)

    assert not call(
        server, "registrar_cotacao", ticker="BTC", preco="300000.00", fonte="x"
    ).is_error

    assert client.get("/api/positions").json()[0]["value_cents"] == 2400


def test_venda_de_cripto_maior_que_a_posicao(server):
    call(server, "registrar_lancamento", **BITCOIN)

    result = call(
        server, "registrar_lancamento", **BITCOIN | {"tipo": "venda", "quantidade": "0.0001"}
    )

    assert result.is_error
    assert "0.00008" in result.content[0].text


def test_lancamento_repetido_pede_confirmacao(server):
    call(server, "registrar_lancamento", **BITCOIN)

    assert call(server, "registrar_lancamento", **BITCOIN).is_error
    assert not call(server, "registrar_lancamento", **BITCOIN, permitir_duplicado=True).is_error


def test_editar_e_apagar_ficam_no_historico(server, factory, client):
    call(server, "registrar_lancamento", **BITCOIN)
    assert not call(server, "editar_lancamento", id=1, quantidade="0.00009").is_error
    assert not call(server, "apagar_lancamento", id=1).is_error

    assert logs(factory) == [
        ("mcp", "criar", "lançamento"),
        ("mcp", "editar", "lançamento"),
        ("mcp", "apagar", "lançamento"),
    ]
    history = client.get("/api/history").json()
    assert history[0]["before"]["quantidade"] == "0.00009"
    assert history[0]["after"] is None
    assert history[1]["before"]["quantidade"] == "0.00008"


def test_aporte_pelo_mcp(server, factory):
    arguments = {"pessoa": "ana", "valor": "100", "data": "2026-01-05"}
    assert not call(server, "registrar_aporte", **arguments).is_error
    assert call(server, "registrar_aporte", **arguments).is_error
    assert not call(server, "editar_aporte", id=1, valor="150.50").is_error
    with factory() as db:
        assert db.get(models.CashMovement, 1).amount_cents == 15050
    assert not call(server, "apagar_aporte", id=1).is_error
    assert [action for _, action, _ in logs(factory)] == ["criar", "editar", "apagar"]


@pytest.mark.parametrize(
    "change",
    [
        {"carteira": "todas"},
        {"quantidade": "0.000000001"},
        {"valor": ""},
        {"data": (dt.date.today() + dt.timedelta(days=1)).isoformat()},
    ],
)
def test_recusa_lancamento_invalido(server, factory, change):
    assert call(server, "registrar_lancamento", **BITCOIN | change).is_error
    assert logs(factory) == []


def test_site_registra_no_historico_e_nao_troca_unidade(factory, client):
    body = {
        "ticker": "LINK",
        "asset_class": "crypto",
        "kind": "buy",
        "date": "2026-01-05",
        "quantity": 150000000,
        "amount_cents": 1000,
    }

    assert client.post("/api/transactions", json=body).status_code == 201
    other = body | {"asset_class": "stock", "quantity": 1, "price_cents": 100}
    assert client.post("/api/transactions", json=other).status_code == 422
    assert logs(factory) == [("site", "criar", "lançamento")]
