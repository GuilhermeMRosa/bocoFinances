"""Planilhas da Área do Investidor da B3.

Movimentação (liquidações e proventos), negociação (dia de cada compra e venda), proventos
recebidos, proventos a receber e posição. Só são lidas as colunas usadas: instituição, conta
e documentos são ignorados.
"""

import datetime as dt
import hashlib
from collections import Counter
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.schemas import normalize_ticker
from app.services.importers.xlsx import InvalidFile, read_sheets

SETTLEMENT = "transferência - liquidação"
INCOME = {"rendimento", "dividendo", "juros sobre capital próprio"}


@dataclass(frozen=True)
class Movement:
    hash: str
    trade: dt.date | None  # negociação; em provento, o pagamento. None se a planilha não diz
    settlement: dt.date | None  # liquidação, quando a planilha diz
    kind: str  # buy, sell ou dividend
    ticker: str
    asset_class: str  # palpite pelo nome do produto
    quantity: int
    price_cents: int  # em provento, o valor total recebido
    note: str = ""


@dataclass(frozen=True)
class Upcoming:
    ticker: str
    label: str
    date: str
    value_cents: int


@dataclass(frozen=True)
class Holding:
    ticker: str
    quantity: Decimal
    close_cents: int


@dataclass(frozen=True)
class Bond:
    code: str
    name: str
    value_cents: int


@dataclass
class Statement:
    kind: str  # movements, trades, income, upcoming ou position
    movements: list[Movement] = field(default_factory=list)
    upcoming: list[Upcoming] = field(default_factory=list)
    holdings: list[Holding] = field(default_factory=list)
    bonds: list[Bond] = field(default_factory=list)
    ignored: list[str] = field(default_factory=list)


def _number(text: str) -> Decimal | None:
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    return value if value.is_finite() and 0 <= value < 10**10 else None


def _cents(value: Decimal) -> int:
    return int((value * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _guess_class(ticker: str, product: str) -> str:
    name = product.upper()
    if "IMOB" in name or " FII" in name:
        return "fii"
    if "ÍNDICE" in name or "INDICE" in name or " ETF" in name:
        return "etf"
    if ticker[-2:] in ("32", "33", "34", "35"):
        return "bdr"
    return "stock"


def _records(rows: list[list[str]], required: tuple[str, ...]) -> list[dict[str, str]]:
    """Linhas depois do cabeçalho, como dicionários. Vazio se a aba não for desse tipo."""
    for index, row in enumerate(rows):
        if all(column in row for column in required):
            return [
                {name: (line[i] if i < len(line) else "") for i, name in enumerate(row)}
                for line in rows[index + 1 :]
            ]
    return []


class _Collector:
    """Monta as linhas de uma planilha, dando um hash estável a cada operação."""

    def __init__(self, kind: str):
        self.result = Statement(kind)
        self.seen: Counter = Counter()

    def add(self, tag, day, kind, ticker, product, units, price, note="", settled=False):
        # linhas idênticas no mesmo arquivo são operações diferentes: entra a ordem
        key = f"{day}|{tag}|{kind}|{ticker}|{units}|{price}"
        self.seen[key] += 1
        digest = hashlib.sha256(f"{key}|{self.seen[key]}".encode()).hexdigest()
        self.result.movements.append(
            Movement(
                digest,
                None if settled else day,
                day if settled else None,
                kind,
                ticker,
                _guess_class(ticker, product),
                units,
                price,
                note,
            )
        )

    def ignore(self, description: str, reason: str):
        self.result.ignored.append(f"{description} ({reason})")


def _day_and_ticker(day: str, code: str) -> tuple[dt.date, str]:
    return dt.datetime.strptime(day, "%d/%m/%Y").date(), normalize_ticker(code)


def _trade_values(record: dict, price_column: str, total_column: str):
    """Quantidade, preço em centavos e aviso. None se a linha não serve."""
    quantity = _number(record["Quantidade"])
    unit = _number(record[price_column])
    total = _number(record[total_column])
    if not quantity or quantity != int(quantity) or not unit or _cents(unit) <= 0:
        return None
    units, price = int(quantity), _cents(unit)
    note = ""
    if total is not None and units * price != _cents(total):
        note = "o total da B3 difere de quantidade x preço por arredondamento"
    return units, price, note


def _movements(records: list[dict[str, str]]) -> Statement:
    rows = _Collector("movements")
    for record in records:
        label = record["Movimentação"]
        product = record["Produto"]
        if not label and not product:
            continue
        description = f"{record['Data']} {label}: {product.split(' - ')[0]}"
        credit = record["Entrada/Saída"].lower().startswith("cr")
        lowered = label.lower()
        if lowered == SETTLEMENT:
            kind = "buy" if credit else "sell"
        elif lowered in INCOME and credit:
            kind = "dividend"
        else:
            rows.ignore(description, "tipo ainda não tratado")
            continue
        try:
            day, ticker = _day_and_ticker(record["Data"], product.split(" - ")[0])
        except ValueError:
            rows.ignore(description, "data ou código não reconhecido")
            continue
        if kind == "dividend":
            total = _number(record["Valor da Operação"])
            if not total or _cents(total) <= 0:
                rows.ignore(description, "sem valor")
                continue
            rows.add(lowered, day, kind, ticker, product, 0, _cents(total))
        elif values := _trade_values(record, "Preço unitário", "Valor da Operação"):
            units, price, note = values
            rows.add(lowered, day, kind, ticker, product, units, price, note, settled=True)
        else:
            rows.ignore(description, "quantidade ou preço não reconhecido")
    return rows.result


def _trades(records: list[dict[str, str]]) -> Statement:
    rows = _Collector("trades")
    for record in records:
        code, label = record["Código de Negociação"], record["Tipo de Movimentação"]
        if not code:
            continue
        description = f"{record['Data do Negócio']} {label}: {code}"
        kind = {"compra": "buy", "venda": "sell"}.get(label.lower())
        values = _trade_values(record, "Preço", "Valor")
        try:
            day, ticker = _day_and_ticker(record["Data do Negócio"], code)
        except ValueError:
            kind = None
        if kind is None or values is None:
            rows.ignore(description, "linha não reconhecida")
            continue
        units, price, note = values
        rows.add("negociação", day, kind, ticker, "", units, price, note)
    return rows.result


def _income(records: list[dict[str, str]]) -> Statement:
    rows = _Collector("income")
    for record in records:
        product, label = record["Produto"], record["Tipo de Evento"]
        if not product or not record["Pagamento"]:
            continue
        description = f"{record['Pagamento']} {label}: {product.split(' - ')[0]}"
        total = _number(record["Valor líquido"])
        try:
            day, ticker = _day_and_ticker(record["Pagamento"], product.split(" - ")[0])
        except ValueError:
            total = None
        if label.lower() not in INCOME or not total or _cents(total) <= 0:
            rows.ignore(description, "tipo ainda não tratado ou sem valor")
            continue
        rows.add("provento " + label.lower(), day, "dividend", ticker, product, 0, _cents(total))
    return rows.result


def _upcoming(records: list[dict[str, str]]) -> Statement:
    result = Statement("upcoming")
    for record in records:
        product = record["Produto"]
        total = _number(record["Valor líquido"])
        if product and total:
            result.upcoming.append(
                Upcoming(
                    product.split(" - ")[0],
                    record["Tipo de Evento"].capitalize(),
                    record["Previsão de pagamento"],
                    _cents(total),
                )
            )
    return result


# colunas que identificam cada planilha, e quem a lê
READERS = (
    (
        (
            "Entrada/Saída",
            "Data",
            "Movimentação",
            "Produto",
            "Quantidade",
            "Preço unitário",
            "Valor da Operação",
        ),
        _movements,
    ),
    (
        (
            "Data do Negócio",
            "Tipo de Movimentação",
            "Código de Negociação",
            "Quantidade",
            "Preço",
            "Valor",
        ),
        _trades,
    ),
    (("Produto", "Pagamento", "Tipo de Evento", "Valor líquido"), _income),
    (("Produto", "Tipo de Evento", "Previsão de pagamento", "Valor líquido"), _upcoming),
)


def parse(content: bytes) -> Statement:
    sheets = read_sheets(content)
    for columns, reader in READERS:
        for rows in sheets:
            if records := _records(rows, columns):
                return reader(records)

    result = Statement("position")
    for rows in sheets:
        listed = _records(rows, ("Código de Negociação", "Quantidade", "Preço de Fechamento"))
        for record in listed:
            quantity = _number(record["Quantidade"])
            close = _number(record["Preço de Fechamento"])
            if record["Código de Negociação"] and quantity and close:
                try:
                    ticker = normalize_ticker(record["Código de Negociação"])
                except ValueError:
                    result.ignored.append("código não reconhecido na posição")
                    continue
                result.holdings.append(Holding(ticker, quantity, _cents(close)))
        for record in _records(rows, ("Produto", "Código", "Indexador", "Vencimento")):
            values = (
                _number(record.get(f"Valor Atualizado {name}", ""))
                for name in ("CURVA", "MTM", "FECHAMENTO")
            )
            value = next((v for v in values if v), None)
            if record["Código"] and value:
                result.bonds.append(Bond(record["Código"], record["Produto"], _cents(value)))
    if not result.holdings and not result.bonds:
        raise InvalidFile(
            "não reconheci a planilha: envie negociação, movimentação, proventos ou posição da B3"
        )
    return result
