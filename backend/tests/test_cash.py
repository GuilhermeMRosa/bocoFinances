import datetime as dt

import pytest
from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app


@pytest.fixture
def client(factory):
    def override():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_o_que_entrou_fecha_com_o_que_saiu_e_o_saldo(client):
    for name, amount in (("Ana", 40000), ("Bia", 30000)):
        owner = client.post("/api/owners", json={"name": name}).json()["id"]
        client.post(
            "/api/cash-movements",
            json={
                "owner_id": owner,
                "date": "2026-01-05",
                "kind": "deposit",
                "amount_cents": amount,
            },
        )
    base = {"ticker": "ABCD3", "asset_class": "stock"}
    for extra in (
        {"kind": "buy", "date": "2026-01-06", "quantity": 10, "price_cents": 5000},
        {
            "kind": "sell",
            "date": "2026-01-15",
            "quantity": 4,
            "price_cents": 6000,
            "fees_cents": 100,
        },
        {"kind": "buy", "date": "2026-01-20", "quantity": 3, "price_cents": 7000},
        {"kind": "dividend", "date": "2026-01-25", "price_cents": 250},
    ):
        assert client.post("/api/transactions", json=base | extra).status_code == 201
    client.post(
        "/api/fixed-income",
        json={"name": "CDB", "date": "2026-01-07", "invested_cents": 500, "value_cents": 500},
    )

    now = client.get("/api/reports/cash").json()
    entered = now["contributed_cents"] + now["sales_cents"] + now["dividends_cents"]
    left = now["purchases_cents"] + now["fees_cents"] + now["fixed_income_cents"]
    assert entered - left == now["balance_cents"]
    assert now["balance_cents"] == client.get("/api/summary").json()["cash_cents"]

    day = client.get("/api/reports/cash?until=2026-01-16").json()
    assert (day["purchases_cents"], day["dividends_cents"]) == (50000, 0)
    assert day["balance_cents"] == 70000 - 50000 + 24000 - 100 - 500
    assert day["unsettled_sales_cents"] == 23900  # venda de quinta liquida na segunda
    later = client.get(f"/api/reports/cash?until={dt.date(2026, 1, 19)}").json()
    assert later["unsettled_sales_cents"] == 0
