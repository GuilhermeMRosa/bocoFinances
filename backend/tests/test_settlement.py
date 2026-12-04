import datetime as dt

import pytest
from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.mcp_server import create_server
from app.services.settlement import estimated_trade, expected_settlement
from tests.test_mcp import call


@pytest.fixture
def client(factory):
    def override():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_pula_fim_de_semana():
    assert expected_settlement(dt.date(2026, 11, 12)) == dt.date(2026, 11, 16)
    assert estimated_trade(dt.date(2026, 11, 16)) == dt.date(2026, 11, 12)


def trade(kind, day, quantity=10, **extra):
    return {
        "ticker": "ABCD3",
        "asset_class": "stock",
        "kind": kind,
        "date": day.isoformat(),
        "quantity": quantity,
        "price_cents": 1000,
    } | extra


def test_venda_de_hoje_fica_a_receber_ate_liquidar(client):
    today = dt.date.today()
    client.post("/api/transactions", json=trade("buy", today - dt.timedelta(days=30)))
    sale = client.post("/api/transactions", json=trade("sell", today, 4)).json()

    assert sale["settlement_estimated"] is True and sale["settlement_date"] is None
    assert client.get("/api/summary").json()["unsettled_sales_cents"] == 4000

    paid = trade("sell", today, 4, settlement_date=today.isoformat())
    assert client.put(f"/api/transactions/{sale['id']}", json=paid).status_code == 200
    assert client.get("/api/summary").json()["unsettled_sales_cents"] == 0


def test_liquidacao_antes_da_negociacao_e_recusada(client):
    body = trade("buy", dt.date(2026, 1, 10), settlement_date="2026-01-09")

    assert client.post("/api/transactions", json=body).status_code == 422


def test_editar_pelo_mcp_preserva_a_liquidacao(client, factory):
    body = trade("buy", dt.date(2026, 1, 5), settlement_date="2026-01-08")
    client.post("/api/transactions", json=body)

    assert not call(create_server(factory), "editar_lancamento", id=1, observacao="x").is_error

    assert client.get("/api/transactions").json()[0]["settlement_date"] == "2026-01-08"
