"""Arquivos fictícios, no mesmo formato das planilhas da B3."""

import io
import zipfile
from xml.sax.saxutils import escape

import pytest
from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app

MOVEMENTS = [
    [
        "Entrada/Saída",
        "Data",
        "Movimentação",
        "Produto",
        "Instituição",
        "Quantidade",
        "Preço unitário",
        "Valor da Operação",
    ],
    [
        "Credito",
        "20/01/2026",
        "Transferência - Liquidação",
        "ABCD3F - EMPRESA S.A.",
        "X",
        2,
        10.5,
        21,
    ],
    [
        "Credito",
        "20/01/2026",
        "Transferência - Liquidação",
        "ABCD3F - EMPRESA S.A.",
        "X",
        2,
        10.5,
        21,
    ],
    ["Credito", "25/01/2026", "Rendimento", "EFGH11 - FUNDO INV IMOB", "X", 10, 0.095, 0.95],
    ["Debito", "26/01/2026", "Transferência - Liquidação", "ABCD3 - EMPRESA S.A.", "X", 1, 12, 12],
    ["Credito", "27/01/2026", "Bonificação em Ativos", "ABCD3 - EMPRESA S.A.", "X", 1, "-", "-"],
]
POSITION = [
    [
        "Produto",
        "Instituição",
        "Conta",
        "Código de Negociação",
        "Quantidade",
        "Preço de Fechamento",
        "Valor Atualizado",
    ],
    ["ABCD3 - EMPRESA S.A.", "X", "000", "ABCD3", 3, 11.14, 33.42],
    ["", "", "", "", "", "", "Total"],
]


def spreadsheet(rows) -> bytes:
    def cell(value):
        if isinstance(value, str):
            return f'<c t="inlineStr"><is><t>{escape(value)}</t></is></c>'
        return f"<c><v>{value}</v></c>"

    body = "".join(f"<row>{''.join(map(cell, row))}</row>" for row in rows)
    xml = (
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{body}</sheetData></worksheet>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", xml)
    return buffer.getvalue()


@pytest.fixture
def client(factory):
    def override():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def send(client, content):
    return client.post(
        "/api/imports/b3/preview",
        content=content,
        headers={"Content-Type": "application/octet-stream"},
    )


def items(rows):
    keys = (
        "hash",
        "date",
        "settlement_date",
        "kind",
        "ticker",
        "asset_class",
        "quantity",
        "price_cents",
    )
    return [{k: row[k] for k in keys} for row in rows]


def test_previa_nao_grava_e_trata_cada_linha(client):
    preview = send(client, spreadsheet(MOVEMENTS)).json()

    rows = preview["movements"]
    assert [(r["kind"], r["ticker"], r["quantity"], r["price_cents"]) for r in rows] == [
        ("buy", "ABCD3", 2, 1050),
        ("buy", "ABCD3", 2, 1050),
        ("dividend", "EFGH11", 0, 95),
        ("sell", "ABCD3", 1, 1200),
    ]
    assert rows[0]["hash"] != rows[1]["hash"]
    assert rows[2]["asset_class"] == "fii"
    assert len(preview["ignored"]) == 1
    assert client.get("/api/transactions").json() == []


def test_data_da_b3_vira_liquidacao(client):
    rows = send(client, spreadsheet(MOVEMENTS)).json()["movements"]

    # terça 20/01: a negociação estimada é sexta 16/01
    assert (rows[0]["date"], rows[0]["settlement_date"]) == ("2026-01-16", "2026-01-20")
    assert (rows[2]["date"], rows[2]["settlement_date"]) == ("2026-01-25", None)


def test_completar_lancamento_feito_a_mao(client):
    body = {
        "ticker": "ABCD3",
        "asset_class": "stock",
        "kind": "buy",
        "date": "2026-01-16",
        "quantity": 2,
        "price_cents": 1100,
    }
    client.post("/api/transactions", json=body)
    row = send(client, spreadsheet(MOVEMENTS)).json()["movements"][0]
    link = {
        "transaction_id": row["match_id"],
        "hash": row["hash"],
        "settlement_date": row["settlement_date"],
    }

    assert client.post("/api/imports/b3/link", json=link).status_code == 204

    saved = client.get("/api/transactions").json()
    assert len(saved) == 1
    assert (saved[0]["date"], saved[0]["settlement_date"], saved[0]["price_cents"]) == (
        "2026-01-16",
        "2026-01-20",
        1100,
    )
    assert send(client, spreadsheet(MOVEMENTS)).json()["movements"][0]["status"] == "imported"


def test_importar_duas_vezes_nao_duplica(client):
    rows = send(client, spreadsheet(MOVEMENTS)).json()["movements"]
    body = {"items": items(rows)}

    assert client.post("/api/imports/b3/confirm", json=body).json() == {"created": 4, "skipped": 0}
    assert client.post("/api/imports/b3/confirm", json=body).json() == {"created": 0, "skipped": 4}
    again = send(client, spreadsheet(MOVEMENTS)).json()["movements"]
    assert {r["status"] for r in again} == {"imported"}
    assert len(client.get("/api/transactions").json()) == 4


def test_aponta_lancamento_parecido_feito_a_mao(client):
    client.post(
        "/api/transactions",
        json={
            "ticker": "ABCD3",
            "asset_class": "stock",
            "kind": "buy",
            "date": "2026-01-16",
            "quantity": 2,
            "price_cents": 1100,
        },
    )

    rows = send(client, spreadsheet(MOVEMENTS)).json()["movements"]

    assert [r["status"] for r in rows] == ["similar", "new", "new", "new"]
    assert "R$ 11,00" in rows[0]["detail"] and "R$ 10,50" in rows[0]["detail"]


def test_venda_sem_a_compra_nao_grava_nada(client):
    rows = send(client, spreadsheet(MOVEMENTS)).json()["movements"]

    response = client.post("/api/imports/b3/confirm", json={"items": items(rows[2:])})

    assert response.status_code == 422
    assert client.get("/api/transactions").json() == []


def test_posicao_compara_e_grava_fechamento(client):
    rows = send(client, spreadsheet(MOVEMENTS)).json()["movements"]
    client.post("/api/imports/b3/confirm", json={"items": items(rows)})

    preview = send(client, spreadsheet(POSITION)).json()
    holding = preview["holdings"][0]
    assert (holding["b3_quantity"], holding["app_quantity"], holding["matches"]) == (3, 3, True)

    body = {"items": [{"ticker": "ABCD3", "price_cents": holding["close_cents"]}]}
    assert client.post("/api/imports/b3/quotes", json=body).json()["created"] == 1
    assert client.get("/api/positions").json()[0]["value_cents"] == 3342


TRADES = [
    [
        "Data do Negócio",
        "Tipo de Movimentação",
        "Mercado",
        "Código de Negociação",
        "Quantidade",
        "Preço",
        "Valor",
    ],
    ["16/01/2026", "Compra", "Fracionário", "ABCD3F", 2, 10.5, 21],
]
INCOME_SHEET = [
    ["Produto", "Pagamento", "Tipo de Evento", "Quantidade", "Preço unitário", "Valor líquido"],
    ["EFGH11 - FUNDO INV IMOB", "25/01/2026", "Rendimento", "10", 0.1, 0.95],
    ["", "", "", "", "", "Total"],
]
UPCOMING = [
    ["Produto", "Tipo", "Tipo de Evento", "Previsão de pagamento", "Conta", "Valor líquido"],
    ["EFGH11 - FUNDO INV IMOB", "Fundo", "RENDIMENTO", "14/02/2026", "000", 0.95],
]


def confirm(client, rows):
    return client.post("/api/imports/b3/confirm", json={"items": items(rows)}).json()


@pytest.mark.parametrize("first, second", [(MOVEMENTS, TRADES), (TRADES, MOVEMENTS)])
def test_mesma_compra_em_duas_planilhas_nao_duplica(client, first, second):
    confirm(client, send(client, spreadsheet(first)).json()["movements"][:1])

    rows = send(client, spreadsheet(second)).json()["movements"]

    assert rows[0]["status"] == "imported"


def test_negociacao_informa_o_dia_certo(client):
    preview = send(client, spreadsheet(TRADES)).json()
    row = preview["movements"][0]

    assert preview["kind"] == "trades"
    assert (row["ticker"], row["date"], row["date_estimated"], row["settlement_date"]) == (
        "ABCD3",
        "2026-01-16",
        False,
        None,
    )


def test_provento_nas_duas_planilhas_entra_uma_vez(client):
    movements = send(client, spreadsheet(MOVEMENTS)).json()["movements"]
    confirm(client, [r for r in movements if r["kind"] == "dividend"])

    preview = send(client, spreadsheet(INCOME_SHEET)).json()

    assert preview["kind"] == "income"
    assert [r["status"] for r in preview["movements"]] == ["imported"]


def test_proventos_a_receber_so_informam(client):
    preview = send(client, spreadsheet(UPCOMING)).json()

    assert preview["movements"] == []
    assert preview["upcoming"] == [
        {"ticker": "EFGH11", "label": "Rendimento", "date": "14/02/2026", "value_cents": 95}
    ]


def test_corrigir_lancamento_com_os_dados_da_b3(client):
    client.post(
        "/api/transactions",
        json={
            "ticker": "ABCD3",
            "asset_class": "stock",
            "kind": "buy",
            "date": "2026-01-10",
            "quantity": 2,
            "price_cents": 1100,
        },
    )
    row = send(client, spreadsheet(TRADES)).json()["movements"][0]
    body = {
        "transaction_id": row["match_id"],
        "hash": row["hash"],
        "date": row["date"],
        "price_cents": row["price_cents"],
    }

    assert client.post("/api/imports/b3/link", json=body).status_code == 204

    saved = client.get("/api/transactions").json()[0]
    assert (saved["date"], saved["price_cents"]) == ("2026-01-16", 1050)


@pytest.mark.parametrize("content", [b"nada", spreadsheet([["outra", "planilha"]])])
def test_arquivo_estranho_e_recusado(client, content):
    assert send(client, content).status_code == 422
