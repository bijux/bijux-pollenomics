from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import posixpath
import re
from typing import cast
from xml.etree.ElementTree import Element, ParseError
from zipfile import BadZipFile, ZipFile

from defusedxml import ElementTree as ET  # type: ignore[import-untyped]

from bijux_pollenomics.core.xml_security import parse_hardened_xml

SPREADSHEET_NS = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
PACKAGE_NS = {"pkg": "http://schemas.openxmlformats.org/package/2006/relationships"}
RELATIONSHIP_ATTRIBUTE = (
    "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
)
CELL_REFERENCE_PATTERN = re.compile(r"([A-Z]+)(\d+)")
_MAX_WORKBOOK_XML_BYTES = 64_000_000
_MAX_WORKBOOK_MEMBERS = 10_000
# SpreadsheetML address limits.
_MAX_WORKBOOK_COLUMNS = 16_384
_MAX_WORKBOOK_ROW_NUMBER = 1_048_576
# This reader intentionally admits a smaller row-major representation. XML tree
# allocation is separately bounded by the uncompressed XML member size.
_MAX_WORKBOOK_MATERIALIZED_ROWS = 100_000
_MAX_WORKBOOK_DECODED_SLOTS = 2_000_000


@contextmanager
def open_workbook(source: Path | BytesIO) -> Iterator[ZipFile]:
    """Translate malformed ZIP containers at the workbook boundary."""
    try:
        with ZipFile(source) as workbook:
            yield workbook
    except BadZipFile as error:
        raise ValueError("Workbook ZIP is malformed") from error


def read_workbook_xml(workbook: ZipFile, name: str) -> Element[str]:
    """Read bounded, uniquely addressed workbook XML without DTD semantics."""
    entries = workbook.infolist()
    if len(entries) > _MAX_WORKBOOK_MEMBERS:
        raise ValueError("Workbook has too many ZIP members")
    if len({entry.filename for entry in entries}) != len(entries):
        raise ValueError("Workbook has duplicate ZIP members")
    if workbook.getinfo(name).file_size > _MAX_WORKBOOK_XML_BYTES:
        raise ValueError(f"Workbook XML exceeds reader limit: {name}")
    try:
        return cast("Element[str]", parse_hardened_xml(workbook.read(name)))
    except ParseError as error:
        raise ValueError(f"Workbook XML is malformed: {name}") from error


def iter_workbook_rows(worksheet: Element[str]) -> Iterator[Element[str]]:
    """Iterate the supported worksheet rows without materializing an index."""
    for index, row in enumerate(
        worksheet.iterfind("main:sheetData/main:row", SPREADSHEET_NS), 1
    ):
        if index > _MAX_WORKBOOK_MATERIALIZED_ROWS:
            raise ValueError("Worksheet rows exceed reader limit")
        yield row


@dataclass(frozen=True)
class CapturedWorkbook:
    """Immutable workbook bytes with their source name for provenance."""

    name: str
    payload: bytes

    def __post_init__(self) -> None:
        if type(self.payload) is not bytes:
            raise ValueError("Workbook payload must be immutable bytes")


def list_xlsx_sheet_names(path: Path | CapturedWorkbook) -> list[str]:
    """Return workbook sheet names in display order."""
    source = BytesIO(path.payload) if isinstance(path, CapturedWorkbook) else Path(path)
    with open_workbook(source) as workbook:
        workbook_document = read_workbook_xml(workbook, "xl/workbook.xml")
        sheets = workbook_document.find("main:sheets", SPREADSHEET_NS)
        if sheets is None:
            return []
        return [
            sheet.attrib.get("name", "")
            for sheet in sheets
            if sheet.attrib.get("name", "")
        ]


def read_xlsx_sheet_rows(
    path: Path | CapturedWorkbook, sheet_name: str
) -> list[list[str]]:
    """Read one worksheet from an XLSX file into row-oriented string values."""
    source = BytesIO(path.payload) if isinstance(path, CapturedWorkbook) else Path(path)
    with open_workbook(source) as workbook:
        name = path.name if isinstance(path, CapturedWorkbook) else Path(path).name
        return _read_sheet_rows(workbook, sheet_name, name)


def read_xlsx_sheet_rows_bytes(payload: bytes, sheet_name: str) -> list[list[str]]:
    """Read a worksheet from already authenticated immutable workbook bytes."""
    if type(payload) is not bytes:
        raise ValueError("Workbook payload must be immutable bytes")
    with open_workbook(BytesIO(payload)) as workbook:
        return _read_sheet_rows(workbook, sheet_name, "captured workbook")


def _read_sheet_rows(
    workbook: ZipFile, sheet_name: str, source: str
) -> list[list[str]]:
    shared_strings = load_shared_strings(workbook)
    sheet_targets = load_sheet_targets(workbook)
    target = sheet_targets.get(sheet_name)
    if target is None:
        raise KeyError(f"Worksheet not found in {source}: {sheet_name}")

    worksheet = read_workbook_xml(workbook, target)
    rows: list[list[str]] = []
    seen_cells: set[tuple[int, int]] = set()
    decoded_slots = 0
    for row in iter_workbook_rows(worksheet):
        row_values: list[str] = []
        row_reference = row.get("r", "")
        if row_reference and (
            not row_reference.isascii()
            or not row_reference.isdigit()
            or not 1 <= int(row_reference) <= _MAX_WORKBOOK_ROW_NUMBER
        ):
            raise ValueError(f"Invalid worksheet row address: {row_reference}")
        row_number = int(row_reference) if row_reference else None
        for cell in row.iterfind("main:c", SPREADSHEET_NS):
            reference = cell.get("r", "")
            match = CELL_REFERENCE_PATTERN.fullmatch(reference.strip().upper())
            if (
                match is None
                or len(match.group(1)) > 3
                or not 1 <= int(match.group(2)) <= _MAX_WORKBOOK_ROW_NUMBER
            ):
                raise ValueError(f"Invalid worksheet cell address: {reference}")
            cell_row = int(match.group(2))
            if row_number is None:
                row_number = cell_row
            if cell_row != row_number:
                raise ValueError(
                    f"Worksheet cell address conflicts with row: {reference}"
                )
            column_index = column_index_from_reference(reference)
            if column_index >= _MAX_WORKBOOK_COLUMNS:
                raise ValueError(f"Worksheet column exceeds reader limit: {reference}")
            new_slots = max(0, column_index + 1 - len(row_values))
            if decoded_slots + new_slots > _MAX_WORKBOOK_DECODED_SLOTS:
                raise ValueError("Worksheet decoded slots exceed reader limit")
            decoded_slots += new_slots
            position = (cell_row, column_index)
            if position in seen_cells:
                raise ValueError(f"Repeated worksheet cell address: {reference}")
            seen_cells.add(position)
            while len(row_values) <= column_index:
                row_values.append("")
            row_values[column_index] = cell_value(cell, shared_strings)
        rows.append(trim_trailing_empty_values(row_values))
    return rows


def load_shared_strings(workbook: ZipFile) -> list[str]:
    """Load the workbook shared-string table."""
    if "xl/sharedStrings.xml" not in workbook.namelist():
        return []
    document = read_workbook_xml(workbook, "xl/sharedStrings.xml")
    values: list[str] = []
    for item in document.findall("main:si", SPREADSHEET_NS):
        values.append(
            "".join(
                node.text or "" for node in item.findall(".//main:t", SPREADSHEET_NS)
            )
        )
    return values


def load_sheet_targets(workbook: ZipFile) -> dict[str, str]:
    """Resolve workbook sheet names to internal worksheet XML targets."""
    workbook_document = read_workbook_xml(workbook, "xl/workbook.xml")
    relationships = read_workbook_xml(workbook, "xl/_rels/workbook.xml.rels")
    relationship_targets = {
        relationship.attrib["Id"]: relationship.attrib["Target"]
        for relationship in relationships.findall("pkg:Relationship", PACKAGE_NS)
    }

    targets: dict[str, str] = {}
    sheets = workbook_document.find("main:sheets", SPREADSHEET_NS)
    if sheets is None:
        return targets

    for sheet in sheets:
        name = sheet.attrib.get("name", "")
        relationship_id = sheet.attrib.get(RELATIONSHIP_ATTRIBUTE, "")
        target = relationship_targets.get(relationship_id, "")
        if name and target:
            targets[name] = posixpath.normpath(
                target.lstrip("/")
                if target.startswith("/")
                else posixpath.join("xl", target)
            )
    return targets


def column_index_from_reference(reference: str) -> int:
    """Convert an XLSX cell reference such as `H3` to a zero-based column index."""
    match = CELL_REFERENCE_PATTERN.fullmatch(reference.strip().upper())
    if match is None:
        return 0
    letters = match.group(1)
    index = 0
    for letter in letters:
        index = index * 26 + (ord(letter) - ord("A") + 1)
    return max(index - 1, 0)


def cell_value(cell: ET.Element, shared_strings: list[str]) -> str:
    """Decode one worksheet cell into a string value."""
    inline_text = "".join(
        node.text or "" for node in cell.findall("main:is//main:t", SPREADSHEET_NS)
    )
    if inline_text:
        return inline_text

    value_node = cell.find("main:v", SPREADSHEET_NS)
    if value_node is None or value_node.text is None:
        return ""

    value = value_node.text
    cell_type = cell.get("t", "")
    if cell_type == "s":
        try:
            return shared_strings[int(value)]
        except (IndexError, ValueError):
            return ""
    if cell_type == "b":
        return "TRUE" if value == "1" else "FALSE"
    return cast(str, value)


def trim_trailing_empty_values(values: list[str]) -> list[str]:
    """Trim empty cells at the end of one worksheet row."""
    last_nonempty_index = -1
    for index, value in enumerate(values):
        if value != "":
            last_nonempty_index = index
    return values[: last_nonempty_index + 1]


__all__ = [
    "list_xlsx_sheet_names",
    "read_xlsx_sheet_rows",
    "read_xlsx_sheet_rows_bytes",
]
