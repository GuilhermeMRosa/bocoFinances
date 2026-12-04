import datetime as dt

import httpx
import pytest
from fastapi.testclient import TestClient

from app import models
from app.db import get_db
from app.main import app
from app.routers.quotes import get_provider
from app.services.quotes.base import Quote, QuoteError
from app.services.quotes.brapi import BrapiProvider


class FakeProvider:
    def __init__(self):
        self.prices = {"ABCD3": 1100}
        self.calls = []
        self.stop = False

    def get(self, ticker):
        self.calls.append(ticker)
        if ticker not in self.prices:
            raise QuoteError("fora do ar", stop=self.stop)
        return Quote(self.prices[ticker], dt.datetime(2026, 1, 5, 12), "brapi")


@pytest.fixture
def provider():
    return FakeProvider()


@pytest.fixture
def client(factory, provider):
    def override():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override
    app.dependency_overrides[get_provider] = lambda: provider
    client = TestClient(app)
    for ticker in ("ABCD3", "EFGH3"):
        data = {
            "ticker": ticker,
            "asset_class": "stock",
            "kind": "buy",
            "date": "2026-01-02",
            "quantity": 10,
            "price_cents": 1000,
        }
        client.post("/api/transactions", json=data)
    yield client
    app.dependency_overrides.clear()


def test_atualizar_grava_o_que_conseguir(client):
    result = client.post("/api/quotes/refresh").json()

    assert result["updated"] == ["ABCD3"]
    assert result["failed"] == [{"ticker": "EFGH3", "error": "fora do ar"}]
    assert client.get("/api/summary").json()["unrealized_cents"] == 1000


def test_cotacao_recente_nao_gasta_nova_consulta(client, provider):
    client.post("/api/quotes/refresh")
    client.post("/api/quotes/refresh")
    client.get("/api/quotes/reference?ticker=abcd3f")

    assert provider.calls.count("ABCD3") == 1


def test_erro_geral_para_de_consultar(client, provider):
    provider.prices, provider.stop = {}, True

    result = client.post("/api/quotes/refresh").json()

    assert len(result["failed"]) == 2
    assert len(provider.calls) == 1


def test_referencia_indisponivel_nao_impede_o_lancamento(client):
    assert client.get("/api/quotes/reference?ticker=ZZZZ3").status_code == 503


def test_salto_grande_fica_marcado_ate_conferir(client, provider, factory):
    asset = client.get("/api/assets").json()[0]["id"]
    client.put(f"/api/assets/{asset}/quote", json={"price_cents": 500})

    client.post("/api/quotes/refresh")
    assert client.get("/api/positions").json()[0]["quote_needs_review"] is True

    client.put(f"/api/assets/{asset}/quote", json={"price_cents": 1100})
    assert client.get("/api/positions").json()[0]["quote_needs_review"] is False
    with factory() as db:
        assert db.get(models.PriceCache, asset).source == "manual"


def test_limite_de_aviso(client):
    assert client.get("/api/settings").json()["price_warning_percent"] == 3
    client.put("/api/settings", json={"price_warning_percent": 5})
    assert client.get("/api/settings").json()["price_warning_percent"] == 5


def brapi(status, body):
    return BrapiProvider("x", httpx.MockTransport(lambda _: httpx.Response(status, text=body)))


def test_brapi_converte_preco_sem_float():
    quote = brapi(200, '{"results":[{"regularMarketPrice":8.975}]}').get("ABCD3")

    assert quote.price_cents == 898


@pytest.mark.parametrize(("status", "stop"), [(401, True), (429, True), (404, False)])
def test_brapi_erros(status, stop):
    with pytest.raises(QuoteError) as error:
        brapi(status, "{}").get("ABCD3")

    assert error.value.stop is stop


def test_brapi_resposta_sem_preco():
    with pytest.raises(QuoteError):
        brapi(200, '{"results":[]}').get("ABCD3")
