from datetime import date

import pytest

from app.services.positions import (
    BUY,
    DIVIDEND,
    SELL,
    InsufficientQuantity,
    Operation,
    calculate_position,
)


def op(kind, quantity, price_cents, day=1, **extra):
    return Operation(kind, date(2026, 1, day), quantity, price_cents, **extra)


def test_preco_medio_ponderado():
    position = calculate_position([op(BUY, 3, 1000), op(BUY, 7, 1200, day=2)])

    assert position.quantity == 10
    assert position.average_price_cents == 1140


def test_resultado_realizado():
    position = calculate_position([op(BUY, 5, 500), op(SELL, 5, 700, day=2)])

    assert position.realized_cents == 1000
    assert position.quantity == 0
    assert position.cost_cents == 0
    assert position.average_price_cents is None


def test_venda_parcial_mantem_preco_medio():
    position = calculate_position([op(BUY, 10, 1140), op(SELL, 4, 1300, day=2)])

    assert position.quantity == 6
    assert position.average_price_cents == 1140
    assert position.realized_cents == 4 * (1300 - 1140)


def test_arredondamento_nao_sobra_centavo():
    # custo de 10,00 em 3 cotas: o preço médio é dízima
    operations = [op(BUY, 1, 333), op(BUY, 2, 333, fees_cents=1)]
    operations += [op(SELL, 1, 500, day=d) for d in (2, 3, 4)]

    position = calculate_position(operations)

    assert position.cost_cents == 0
    assert position.realized_cents == 1500 - 1000


def test_taxas_entram_no_custo_e_saem_da_venda():
    position = calculate_position(
        [op(BUY, 10, 1000, fees_cents=50), op(SELL, 10, 1100, day=2, fees_cents=30)]
    )

    assert position.realized_cents == 11000 - 30 - 10050


def test_provento_nao_altera_custo():
    position = calculate_position([op(BUY, 10, 900), op(DIVIDEND, 0, 85, day=2)])

    assert position.cost_cents == 9000
    assert position.dividends_cents == 85


def test_ordem_segue_a_data_e_nao_a_digitacao():
    position = calculate_position([op(SELL, 1, 700, day=2), op(BUY, 1, 500, day=1)])

    assert position.realized_cents == 200


def test_venda_maior_que_a_posicao():
    with pytest.raises(InsufficientQuantity):
        calculate_position([op(BUY, 2, 500), op(SELL, 3, 700, day=2)])


def test_compra_e_venda_no_mesmo_dia():
    position = calculate_position([op(SELL, 1, 700, order=1), op(BUY, 1, 500, order=2)])

    assert position.realized_cents == 200
