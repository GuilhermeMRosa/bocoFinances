"""Regras de posição: preço médio e resultado.

Dinheiro é sempre um inteiro em centavos. O custo total da posição é guardado,
e o preço médio é derivado dele, para o arredondamento não se acumular.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

BUY = "buy"
SELL = "sell"
DIVIDEND = "dividend"

# cripto é contada em unidades de 0,00000001, sempre como inteiro
CRYPTO_SCALE = 10**8


@dataclass(frozen=True)
class Operation:
    kind: str
    date: date
    quantity: int
    price_cents: int  # preço unitário; em provento, o valor total recebido
    fees_cents: int = 0
    order: int = 0  # desempate entre lançamentos do mesmo dia
    amount_cents: int | None = None  # valor da operação, quando informado direto
    scale: int = 1  # quantas unidades de quantidade formam 1 do ativo

    @property
    def gross_cents(self) -> int:
        """Valor de uma compra ou venda, sem taxas."""
        if self.amount_cents is not None:
            return self.amount_cents
        return self.quantity * self.price_cents


@dataclass(frozen=True)
class Sale:
    date: date
    proceeds_cents: int  # valor vendido, sem descontar taxas
    result_cents: int  # contra o preço médio, já com as taxas


@dataclass
class Position:
    quantity: int = 0
    cost_cents: int = 0
    realized_cents: int = 0
    dividends_cents: int = 0
    sales: list[Sale] = field(default_factory=list)

    @property
    def average_price_cents(self) -> int | None:
        if self.quantity == 0:
            return None
        return round_cents(Decimal(self.cost_cents) / self.quantity)


class InsufficientQuantity(ValueError):
    def __init__(self, operation: Operation, held: int):
        self.operation = operation
        self.held = held
        super().__init__(
            f"venda de {format_quantity(operation.quantity, operation.scale)} "
            f"em {operation.date:%d/%m/%Y} "
            f"maior que a posição de {format_quantity(held, operation.scale)}"
        )


def round_cents(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _sort_key(op: Operation):
    # no mesmo dia, as compras vêm antes, independente da ordem de digitação
    return (op.date, op.kind != BUY, op.order)


def format_quantity(quantity: int, scale: int) -> str:
    if scale == 1:
        return str(quantity)
    return f"{(Decimal(quantity) / scale).normalize():f}"


def calculate_position(operations: Iterable[Operation]) -> Position:
    position = Position()
    for op in sorted(operations, key=_sort_key):
        if op.kind == BUY:
            position.quantity += op.quantity
            position.cost_cents += op.gross_cents + op.fees_cents
        elif op.kind == SELL:
            if op.quantity > position.quantity:
                raise InsufficientQuantity(op, position.quantity)
            removed = round_cents(Decimal(position.cost_cents) * op.quantity / position.quantity)
            proceeds = op.gross_cents - op.fees_cents
            position.quantity -= op.quantity
            position.cost_cents -= removed
            position.realized_cents += proceeds - removed
            position.sales.append(Sale(op.date, op.gross_cents, proceeds - removed))
        elif op.kind == DIVIDEND:
            position.dividends_cents += op.price_cents - op.fees_cents
        else:
            raise ValueError(f"tipo de operação desconhecido: {op.kind}")
    return position
