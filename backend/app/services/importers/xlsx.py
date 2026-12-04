"""Leitura de planilhas xlsx só com a biblioteca padrão."""

import io
import re
import zipfile
from xml.etree import ElementTree

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
MAX_UNPACKED = 20 * 1024 * 1024
SHEET = re.compile(r"^xl/worksheets/sheet(\d+)\.xml$")


class InvalidFile(ValueError):
    pass


def _column(reference: str) -> int:
    number = 0
    for letter in reference:
        if not letter.isalpha():
            break
        number = number * 26 + ord(letter.upper()) - 64
    return number - 1


def _text(element) -> str:
    return "".join(t.text or "" for t in element.iter(NS + "t"))


def _rows(root, shared: list[str]) -> list[list[str]]:
    rows = []
    for row in root.iter(NS + "row"):
        values = {}
        for position, cell in enumerate(row.findall(NS + "c")):
            kind = cell.get("t")
            value = cell.find(NS + "v")
            if kind == "inlineStr":
                text = _text(cell)
            elif value is None or value.text is None:
                continue
            elif kind == "s":
                text = shared[int(value.text)]
            else:
                text = value.text
            reference = cell.get("r")
            index = _column(reference) if reference else position
            if not 0 <= index < 200:
                raise InvalidFile("planilha com colunas demais")
            values[index] = text.strip()
        if values:
            rows.append([values.get(i, "") for i in range(max(values) + 1)])
    return rows


def read_sheets(content: bytes) -> list[list[list[str]]]:
    """Cada aba como lista de linhas, com todas as células em texto."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if sum(item.file_size for item in archive.infolist()) > MAX_UNPACKED:
                raise InvalidFile("planilha grande demais")
            names = archive.namelist()
            shared = []
            if "xl/sharedStrings.xml" in names:
                root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
                shared = [_text(item) for item in root.findall(NS + "si")]
            sheets = sorted(
                (n for n in names if SHEET.match(n)), key=lambda n: int(SHEET.match(n)[1])
            )
            return [_rows(ElementTree.fromstring(archive.read(n)), shared) for n in sheets]
    except InvalidFile:
        raise
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, IndexError, ValueError) as error:
        raise InvalidFile("não é uma planilha xlsx válida") from error
