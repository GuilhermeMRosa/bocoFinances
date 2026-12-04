import datetime as dt
import io
import zipfile
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.routers.reports import get_indices
from app.services import reports
from app.services.benchmark import cdi_value, ipca_value
from app.services.indices import BcbProvider, IndexUnavailable


class FakeIndices:
    def __init__(self, fail=False):
        self.fail = fail

    def series(self, code, start, end):
        if self.fail:
            raise IndexUnavailable("fora do ar")
        return [(start, Decimal("1"))]


@pytest.fixture
def client(factory):
    def override():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override
    app.dependency_overrides[get_indices] = FakeIndices
    yield TestClient(app)
    app.dependency_overrides.clear()


def add(client, kind, date, quantity=0, price=0, ticker="ABCD3", **extra):
    body = {
        "ticker": ticker,
        "asset_class": "stock",
        "kind": kind,
        "date": date,
        "quantity": quantity,
        "price_cents": price,
    } | extra
    assert client.post("/api/transactions", json=body).status_code == 201


def test_proventos_por_mes_e_por_ativo(client, factory):
    add(client, "dividend", "2025-01-10", price=100)
    add(client, "dividend", "2026-01-05", price=250, fees_cents=50)
    add(client, "dividend", "2026-01-20", price=300, ticker="EFGH3")

    with factory() as db:
        report = reports.dividends(db, None, dt.date(2026, 6, 1))

    assert (report.total_cents, report.last_12_months_cents) == (600, 500)
    assert [(m.month, m.value_cents) for m in report.months] == [("2026-01", 500), ("2025-01", 100)]
    assert [(a.ticker, a.value_cents) for a in report.assets] == [("ABCD3", 300), ("EFGH3", 300)]


def test_janela_de_12_meses_em_dezembro(client, factory):
    add(client, "dividend", "2025-12-31", price=100)
    add(client, "dividend", "2026-01-01", price=10)

    with factory() as db:
        assert reports.dividends(db, None, dt.date(2026, 12, 4)).last_12_months_cents == 10


def test_vendas_por_mes_e_classe(client):
    add(client, "buy", "2026-01-05", 10, 1000)
    add(client, "sell", "2026-02-10", 4, 1500, fees_cents=100)
    add(client, "sell", "2026-02-20", 1, 500)

    assert client.get("/api/reports/sales").json() == [
        {"month": "2026-02", "asset_class": "stock", "sold_cents": 6500, "result_cents": 1400}
    ]


def test_cdi_so_conta_os_dias_depois_do_aporte():
    series = [(dt.date(2026, 1, day), Decimal("1")) for day in (2, 5, 6)]
    flows = [(dt.date(2026, 1, 5), 10000), (dt.date(2026, 1, 6), -5000)]

    assert cdi_value(flows, series) == 5151  # 10000 * 1,01^2 - 5000 * 1,01


def test_ipca_proporcional_no_mes_do_aporte():
    series = [(dt.date(2026, 4, 1), Decimal("10")), (dt.date(2026, 5, 1), Decimal("10"))]

    assert ipca_value([(dt.date(2026, 4, 30), 10000)], series) == 11000
    assert ipca_value([(dt.date(2026, 4, 15), 10000)], series) == 11537  # 10000 * 1,1^1,5


def test_comparacao_e_banco_central_fora_do_ar(client):
    client.post("/api/owners", json={"name": "Ana"})
    client.post(
        "/api/cash-movements",
        json={"owner_id": 1, "date": "2026-01-05", "kind": "deposit", "amount_cents": 10000},
    )

    result = client.get("/api/reports/benchmark").json()
    assert (result["contributed_cents"], result["current_cents"]) == (10000, 10000)
    assert result["cdi"]["value_cents"] == 10100

    app.dependency_overrides[get_indices] = lambda: FakeIndices(fail=True)
    result = client.get("/api/reports/benchmark").json()
    assert result["cdi"] is None and len(result["errors"]) == 2


@pytest.mark.parametrize(
    "response, expected",
    [
        (
            httpx.Response(200, json=[{"data": "02/01/2026", "valor": "0.05"}]),
            [(dt.date(2026, 1, 2), Decimal("0.05"))],
        ),
        (httpx.Response(404), []),
    ],
)
def test_leitura_da_serie_do_banco_central(response, expected):
    provider = BcbProvider(httpx.MockTransport(lambda request: response))

    assert provider.series(12, dt.date(2026, 1, 1), dt.date(2026, 1, 3)) == expected


def test_resposta_estranha_do_banco_central():
    provider = BcbProvider(httpx.MockTransport(lambda request: httpx.Response(200, text="<html>")))

    with pytest.raises(IndexUnavailable):
        provider.series(12, dt.date(2026, 1, 1), dt.date(2026, 1, 3))


def test_exportacao_em_csv_neutraliza_formula(client):
    add(client, "buy", "2026-01-05", 2, 1234, notes="=1+1")

    response = client.get("/api/export")
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    text = archive.read("lancamentos.csv").decode("utf-8-sig")

    assert archive.namelist() == ["lancamentos.csv", "aportes.csv", "renda_fixa.csv"]
    assert "R$ 24,68" in text and ";'=1+1" in text
