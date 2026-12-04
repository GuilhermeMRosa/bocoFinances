import pytest
from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app


@pytest.fixture
def client(factory):
    def override():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def owner(client, name="Ana"):
    return client.post("/api/owners", json={"name": name}).json()["id"]


def launch(client, owner_id, **changes):
    data = {
        "owner_id": owner_id,
        "ticker": "ABCD3",
        "asset_class": "stock",
        "kind": "buy",
        "date": "2026-01-10",
        "quantity": 10,
        "price_cents": 1000,
    }
    return client.post("/api/transactions", json=data | changes)


def test_fracionario_vira_ticker_base(client):
    ana = owner(client)

    assert launch(client, ana, ticker="abcd3f").json()["ticker"] == "ABCD3"
    launch(client, ana)

    assert len(client.get("/api/assets").json()) == 1


def test_venda_sem_posicao_e_recusada_e_nao_grava(client):
    response = launch(client, owner(client), kind="sell")

    assert response.status_code == 422
    assert client.get("/api/transactions").json() == []
    assert client.get("/api/assets").json() == []


def test_nao_exclui_compra_que_sustenta_venda(client):
    ana = owner(client)
    compra = launch(client, ana).json()["id"]
    launch(client, ana, kind="sell", date="2026-01-11")

    assert client.delete(f"/api/transactions/{compra}").status_code == 422
    assert len(client.get("/api/transactions").json()) == 2


def test_editar_lancamento(client):
    ana = owner(client)
    compra = launch(client, ana).json()
    data = {**compra, "price_cents": 1200}

    response = client.put(f"/api/transactions/{compra['id']}", json=data)

    assert response.status_code == 200
    assert client.get("/api/positions").json()[0]["average_price_cents"] == 1200


def test_preco_medio_por_dono_e_total(client):
    ana, bia = owner(client), owner(client, "Bia")
    launch(client, ana, price_cents=1000)
    launch(client, bia, price_cents=2000)
    launch(client, ana, kind="sell", date="2026-01-12", price_cents=1500)

    total = client.get("/api/positions").json()[0]

    assert (total["quantity"], total["average_price_cents"]) == (10, 2000)
    assert client.get("/api/summary").json()["realized_cents"] == 5000
    assert client.get(f"/api/positions?owner={ana}").json() == []


def test_resumo_com_cotacao_manual_e_aporte(client):
    ana = owner(client)
    launch(client, ana)
    asset = client.get("/api/assets").json()[0]["id"]
    client.post(
        "/api/cash-movements",
        json={"owner_id": ana, "date": "2026-01-01", "kind": "deposit", "amount_cents": 15000},
    )

    before = client.get("/api/summary").json()
    client.put(f"/api/assets/{asset}/quote", json={"price_cents": 1100})
    after = client.get("/api/summary").json()

    assert (before["missing_quotes"], before["value_cents"]) == (1, 10000)
    assert (after["value_cents"], after["unrealized_cents"]) == (11000, 1000)
    assert (after["contributed_cents"], after["cash_cents"]) == (15000, 5000)


def test_valor_com_casas_decimais_e_recusado(client):
    assert launch(client, owner(client), price_cents=10.5).status_code == 422


def test_dono_repetido(client):
    owner(client)

    assert client.post("/api/owners", json={"name": "ana"}).status_code == 409


def deposit(client, owner_id, amount, day="2026-01-01", **extra):
    data = {"owner_id": owner_id, "date": day, "kind": "deposit", "amount_cents": amount}
    return client.post("/api/cash-movements", json=data | extra)


def shares(client):
    result = client.get("/api/shares").json()
    return result, {p["owner_name"]: p for p in result["people"]}


def test_proporcao_e_cotas_divergem_quando_a_carteira_valorizou(client):
    ana, bia = owner(client), owner(client, "Bia")
    deposit(client, ana, 10000)
    launch(client, None)
    asset = client.get("/api/assets").json()[0]["id"]
    client.put(f"/api/assets/{asset}/quote", json={"price_cents": 1500})
    deposit(client, bia, 10000, day="2026-02-01", pool_value_cents=15000)

    result, people = shares(client)

    assert (result["total_cents"], result["estimated_movements"]) == (25000, 0)
    assert people["Ana"]["proportion"]["value_cents"] == 12500
    assert people["Ana"]["quotas"]["value_cents"] == 15000
    assert people["Bia"]["quotas"]["value_cents"] == 10000


def test_divisao_nao_perde_centavo_e_avisa_estimativa(client):
    for name in ("Ana", "Bia", "Caio"):
        deposit(client, owner(client, name), 100)
    deposit(client, 1, 1, kind="withdrawal")

    result, _ = shares(client)

    assert result["estimated_movements"] == 3
    for method in ("proportion", "quotas"):
        assert sum(p[method]["value_cents"] for p in result["people"]) == result["total_cents"]


def rename(client, name, wallet=0):
    return client.put(f"/api/wallets/{wallet}", json={"name": name})


def new_wallet(client, name="Viagem"):
    return client.post("/api/wallets", json={"name": name})


def test_carteira_conjunta_pode_ganhar_nome(client):
    assert client.get("/api/wallets").json() == [{"id": 0, "name": "Conjunta"}]
    launch(client, None)

    assert rename(client, "  Besties ").json() == {"id": 0, "name": "Besties"}
    assert client.get("/api/transactions").json()[0]["owner_name"] == "Besties"
    assert rename(client, "Conjunta").status_code == 200


def test_nome_de_carteira_nao_confunde_com_pessoa_ou_filtro(client):
    owner(client)

    assert rename(client, "ana").status_code == 422
    assert rename(client, "Todos").status_code == 422
    assert rename(client, "   ").status_code == 422
    rename(client, "Besties")
    assert new_wallet(client, "besties").status_code == 422
    assert client.post("/api/owners", json={"name": "besties"}).status_code == 409


def test_carteiras_conjuntas_tem_saldo_posicao_e_divisao_proprios(client):
    ana, bia = owner(client), owner(client, "Bia")
    trip = new_wallet(client).json()["id"]
    deposit(client, ana, 50000)
    deposit(client, bia, 30000, wallet_id=trip)
    launch(client, None, wallet_id=trip)

    first = client.get("/api/summary?owner=0").json()
    other = client.get(f"/api/summary?owner=-{trip}").json()

    assert (first["cash_cents"], first["cost_cents"]) == (50000, 0)
    assert (other["cash_cents"], other["cost_cents"]) == (20000, 10000)
    assert client.get("/api/positions?owner=0").json() == []
    result = client.get(f"/api/shares?wallet={trip}").json()
    assert [p["owner_name"] for p in result["people"]] == ["Bia"]
    assert client.get("/api/summary").json()["contributed_cents"] == 80000


def test_percentual_de_uma_carteira_nao_afeta_a_outra(client):
    ana, bia = owner(client), owner(client, "Bia")
    trip = new_wallet(client).json()["id"]
    body = {"method": "custom", "percents": [{"owner_id": ana, "basis_points": 10000}]}

    assert client.put(f"/api/shares/division?wallet={trip}", json=body).status_code == 200

    assert client.get("/api/shares").json()["custom_defined"] is False
    assert client.get(f"/api/shares?wallet={trip}").json()["method"] == "custom"
    assert bia


def test_venda_nao_usa_posicao_de_outra_carteira(client):
    trip = new_wallet(client).json()["id"]
    launch(client, None)

    assert launch(client, None, kind="sell", wallet_id=trip).status_code == 422


def test_so_apaga_carteira_vazia_e_nunca_a_primeira(client):
    trip = new_wallet(client).json()["id"]
    launch(client, None, wallet_id=trip)

    assert client.delete(f"/api/wallets/{trip}").status_code == 422
    assert client.delete("/api/wallets/0").status_code == 422
    empty = new_wallet(client, "Reserva").json()["id"]
    assert client.delete(f"/api/wallets/{empty}").status_code == 204
    assert launch(client, None, wallet_id=99).status_code == 422


def divide(client, method, *percents):
    body = {"method": method}
    if percents:
        body["percents"] = [{"owner_id": o, "basis_points": p} for o, p in percents]
    return client.put("/api/shares/division", json=body)


def test_divisao_personalizada_ignora_quanto_cada_um_colocou(client):
    ana, bia = owner(client), owner(client, "Bia")
    deposit(client, ana, 7001)
    deposit(client, bia, 3000)

    assert divide(client, "custom", (ana, 5000), (bia, 5000)).status_code == 200
    result, people = shares(client)

    assert (result["method"], result["custom_defined"]) == ("custom", True)
    parts = [people[name]["custom"]["value_cents"] for name in ("Ana", "Bia")]
    assert sum(parts) == 10001 and abs(parts[0] - parts[1]) == 1
    assert people["Ana"]["contributed_cents"] == 7001
    assert people["Ana"]["proportion"]["value_cents"] == 7001


def test_trocar_de_metodo_mantem_os_percentuais(client):
    ana, bia = owner(client), owner(client, "Bia")
    deposit(client, ana, 10000)
    divide(client, "custom", (ana, 4000), (bia, 6000))

    divide(client, "proportion")
    result, people = shares(client)

    assert (result["method"], result["custom_defined"]) == ("proportion", True)
    # quem tem percentual aparece mesmo sem ter aportado
    assert people["Bia"]["custom"]["value_cents"] == 6000


def test_divisao_personalizada_invalida_e_recusada(client):
    ana = owner(client)

    assert divide(client, "custom").status_code == 422
    assert divide(client, "custom", (ana, 9999)).status_code == 422
    assert divide(client, "custom", (ana, 5000), (ana, 5000)).status_code == 422
    assert divide(client, "custom", (99, 10000)).status_code == 422
    assert shares(client)[0]["method"] == "proportion"


def test_distribuir_saldo_grava_compras_conjuntas(client):
    ana = owner(client)
    deposit(client, ana, 20000)
    items = [
        {"ticker": "ABCD3", "asset_class": "stock", "quantity": 1, "price_cents": 11785},
        {"ticker": "EFGH11", "asset_class": "fii", "quantity": 5, "price_cents": 897},
    ]

    response = client.post("/api/transactions/batch", json={"date": "2026-01-02", "items": items})

    assert response.status_code == 201
    assert {t["owner_name"] for t in response.json()} == {"Conjunta"}
    assert client.get("/api/summary?owner=0").json()["cash_cents"] == 3730
    assert client.get(f"/api/positions?owner={ana}").json() == []


def test_lote_com_item_invalido_nao_grava_nada(client):
    items = [
        {"ticker": "ABCD3", "asset_class": "stock", "quantity": 1, "price_cents": 100},
        {"ticker": "!!", "asset_class": "stock", "quantity": 1, "price_cents": 100},
    ]

    response = client.post("/api/transactions/batch", json={"date": "2026-01-02", "items": items})

    assert response.status_code == 422
    assert client.get("/api/transactions").json() == []


def test_aporte_individual_fica_fora_da_carteira_conjunta(client):
    ana = owner(client)
    deposit(client, ana, 5000)
    deposit(client, ana, 700, shared=False)

    assert client.get("/api/summary?owner=0").json()["cash_cents"] == 5000
    assert client.get(f"/api/summary?owner={ana}").json()["cash_cents"] == 700
    assert client.get("/api/summary").json()["cash_cents"] == 5700


def test_renda_fixa_sai_do_saldo_e_entra_no_valor(client):
    ana = owner(client)
    deposit(client, ana, 1000)
    data = {"name": "CDB", "date": "2026-01-02", "invested_cents": 447, "value_cents": 450}

    created = client.post("/api/fixed-income", json=data).json()
    summary = client.get("/api/summary").json()

    assert (summary["cash_cents"], summary["value_cents"]) == (553, 450)
    assert summary["unrealized_cents"] == 3
    client.put(f"/api/fixed-income/{created['id']}", json=data | {"value_cents": 460})
    assert client.get("/api/summary").json()["unrealized_cents"] == 13
