from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import posixpath
import re
from typing import cast
from zipfile import ZipFile

from defusedxml import ElementTree as ET  # type: ignore[import-untyped]

SPREADSHEET_NS = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
PACKAGE_NS = {"pkg": "http://schemas.openxmlformats.org/package/2006/relationships"}
RELATIONSHIP_ATTRIBUTE = (
    "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
)
CELL_REFERENCE_PATTERN = re.compile(r"([A-Z]{1,3})([1-9][0-9]{0,6})")
_MAX_ROWS = 1_048_576
_MAX_COLUMNS = 16_384
_MAX_PROJECTED_CELLS = 2_000_000
_MAX_XML_BYTES = 64 * 1024 * 1024
_MAX_EXPANDED_BYTES = 256 * 1024 * 1024
_MAX_MEMBERS = 4096


def read_workbook_xml(workbook: ZipFile, member: str) -> ET.Element:
    """Parse a single owned XML part under the workbook's expanded size limits."""
    entries = workbook.infolist()
    if len(entries) > _MAX_MEMBERS:
        raise ValueError("Workbook exceeds the member limit")
    if sum(entry.file_size for entry in entries) > _MAX_EXPANDED_BYTES:
        raise ValueError("Workbook exceeds the expanded size limit")
    for entry in entries:
        if (
            entry.filename.casefold().endswith((".xml", ".rels"))
            and entry.file_size > _MAX_XML_BYTES
        ):
            raise ValueError(
                f"Workbook XML member exceeds the size limit: {entry.filename}"
            )
    matches = [entry for entry in entries if entry.filename == member]
    if len(matches) != 1:
        raise ValueError(f"Missing or repeated workbook XML member: {member}")
    (entry,) = matches
    if entry.file_size > _MAX_XML_BYTES:
        raise ValueError(f"Workbook XML member exceeds the size limit: {member}")
    with workbook.open(entry) as stream:
        content = stream.read(entry.file_size + 1)
    if len(content) != entry.file_size:
        raise ValueError(f"Workbook XML member size differs: {member}")
    return ET.fromstring(
        content, forbid_dtd=True, forbid_entities=True, forbid_external=True
    )


def shared_string_at(value: str, shared_strings: Sequence[str]) -> str:
    """Resolve one unsigned source index in the declared shared-string table."""
    if re.fullmatch(r"[0-9]{1,10}", value) is None:
        raise ValueError("Invalid workbook shared-string index")
    index = int(value)
    if index >= len(shared_strings):
        raise ValueError("Workbook shared-string index is out of range")
    return shared_strings[index]


def worksheet_display_text(element: ET.Element) -> str:
    """Read displayed text and rich runs without adjoining phonetic guides."""
    text: list[str] = []
    for child in element:
        if child.tag == f"{{{SPREADSHEET_NS['main']}}}t":
            text.append(child.text or "")
        elif child.tag == f"{{{SPREADSHEET_NS['main']}}}r":
            text.extend(
                node.text or "" for node in child.findall("main:t", SPREADSHEET_NS)
            )
    return "".join(text)


def _worksheet_names(document: ET.Element) -> dict[str, str]:
    """Keep display order while refusing workbook names with competing owners."""
    names: dict[str, str] = {}
    seen: set[str] = set()
    for sheet in document.findall("main:sheets/main:sheet", SPREADSHEET_NS):
        name = sheet.get("name", "")
        if not name.strip() or name.casefold() in seen:
            raise ValueError(f"Missing or repeated workbook sheet name: {name}")
        seen.add(name.casefold())
        names[name] = sheet.get(RELATIONSHIP_ATTRIBUTE, "")
    return names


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
    with ZipFile(source) as workbook:
        return list(_worksheet_names(read_workbook_xml(workbook, "xl/workbook.xml")))


def read_xlsx_sheet_rows(
    path: Path | CapturedWorkbook, sheet_name: str
) -> list[list[str]]:
    """Read one worksheet from an XLSX file into row-oriented string values."""
    source = BytesIO(path.payload) if isinstance(path, CapturedWorkbook) else Path(path)
    with ZipFile(source) as workbook:
        name = path.name if isinstance(path, CapturedWorkbook) else Path(path).name
        return _read_sheet_rows(workbook, sheet_name, name)


def read_xlsx_sheet_rows_bytes(payload: bytes, sheet_name: str) -> list[list[str]]:
    """Read a worksheet from already authenticated immutable workbook bytes."""
    if type(payload) is not bytes:
        raise ValueError("Workbook payload must be immutable bytes")
    with ZipFile(BytesIO(payload)) as workbook:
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
    sheet_data = worksheet.findall("main:sheetData", SPREADSHEET_NS)
    if (
        worksheet.tag != f"{{{SPREADSHEET_NS['main']}}}worksheet"
        or len(sheet_data) != 1
    ):
        raise ValueError(f"Selected workbook member is not a worksheet: {target}")
    rows: list[list[str]] = []
    seen_rows: set[int] = set()
    allocated = 0
    for row in sheet_data[0].findall("main:row", SPREADSHEET_NS):
        cells: dict[int, str] = {}
        row_reference = row.get("r")
        if row_reference is not None and (
            re.fullmatch(r"[1-9][0-9]{0,6}", row_reference) is None
            or int(row_reference) > _MAX_ROWS
        ):
            raise ValueError(f"Invalid worksheet row address: {row_reference}")
        row_number = int(row_reference) if row_reference is not None else None
        for cell in row.findall("main:c", SPREADSHEET_NS):
            reference = cell.get("r", "")
            match = CELL_REFERENCE_PATTERN.fullmatch(reference.strip().upper())
            if match is None or int(match.group(2)) > _MAX_ROWS:
                raise ValueError(f"Invalid worksheet cell address: {reference}")
            cell_row = int(match.group(2))
            if row_number is None:
                row_number = cell_row
            if cell_row != row_number:
                raise ValueError(
                    f"Worksheet cell address conflicts with row: {reference}"
                )
            column_index = column_index_from_reference(reference)
            if column_index in cells:
                raise ValueError(f"Repeated worksheet cell address: {reference}")
            cells[column_index] = cell_value(cell, shared_strings)
        if row_number is not None:
            if row_number in seen_rows:
                raise ValueError(f"Repeated physical worksheet row: {row_number}")
            seen_rows.add(row_number)
        width = max(cells, default=-1) + 1
        allocated += width
        if allocated > _MAX_PROJECTED_CELLS:
            raise ValueError("Workbook worksheet exceeds the projected cell limit")
        row_values = [""] * width
        for column_index, value in cells.items():
            row_values[column_index] = value
        rows.append(trim_trailing_empty_values(row_values))
    return rows


def load_shared_strings(workbook: ZipFile) -> list[str]:
    """Load the workbook shared-string table."""
    if "xl/sharedStrings.xml" not in workbook.namelist():
        return []
    document = read_workbook_xml(workbook, "xl/sharedStrings.xml")
    return [
        worksheet_display_text(item)
        for item in document.findall("main:si", SPREADSHEET_NS)
    ]


def load_sheet_targets(workbook: ZipFile) -> dict[str, str]:
    """Resolve unique workbook sheet and relationship identities."""
    names = _worksheet_names(read_workbook_xml(workbook, "xl/workbook.xml"))
    relationships = read_workbook_xml(workbook, "xl/_rels/workbook.xml.rels")
    relationship_targets: dict[str, ET.Element] = {}
    for relationship in relationships.findall("pkg:Relationship", PACKAGE_NS):
        ident = relationship.get("Id", "")
        if not ident or ident in relationship_targets:
            raise ValueError(f"Missing or repeated workbook relationship ID: {ident}")
        relationship_targets[ident] = relationship
    targets: dict[str, str] = {}
    for name, relationship_id in names.items():
        relationship = relationship_targets.get(relationship_id)
        if relationship is None:
            raise ValueError(f"Missing worksheet relationship: {name}")
        target = relationship.get("Target", "")
        if not target or "\\" in target or relationship.get("TargetMode") == "External":
            raise ValueError(f"Invalid worksheet relationship target: {name}")
        path = posixpath.normpath(
            target.lstrip("/")
            if target.startswith("/")
            else posixpath.join("xl", target)
        )
        if not path.startswith("xl/") or not path.endswith(".xml"):
            raise ValueError(f"Invalid worksheet XML target: {name}")
        if path in targets.values():
            raise ValueError(f"Multiple sheet names identify one worksheet: {name}")
        targets[name] = path
    return targets


def column_index_from_reference(reference: str) -> int:
    """Convert a bounded XLSX address such as H3 to a zero-based column."""
    match = CELL_REFERENCE_PATTERN.fullmatch(reference.strip().upper())
    if match is None or int(match.group(2)) > _MAX_ROWS:
        raise ValueError(f"Invalid worksheet cell address: {reference}")
    index = 0
    for letter in match.group(1):
        index = index * 26 + ord(letter) - ord("A") + 1
    if index > _MAX_COLUMNS:
        raise ValueError(f"Worksheet column exceeds the supported range: {reference}")
    return index - 1


def cell_value(cell: ET.Element, shared_strings: list[str]) -> str:
    """Decode a literal value while preserving missing cells and inline runs."""
    inline_nodes = cell.findall("main:is", SPREADSHEET_NS)
    value_nodes = cell.findall("main:v", SPREADSHEET_NS)
    if len(inline_nodes) > 1 or len(value_nodes) > 1:
        raise ValueError("Repeated workbook cell value")
    cell_type = cell.get("t", "")
    if cell_type == "inlineStr":
        if not value_nodes and len(inline_nodes) == 1:
            return worksheet_display_text(inline_nodes[0])
        raise ValueError("Conflicting inline workbook value")
    if inline_nodes:
        raise ValueError("Inline value on non-inline workbook cell")
    value_node = value_nodes[0] if value_nodes else None
    if value_node is None or value_node.text is None:
        if cell_type == "s":
            raise ValueError("Missing workbook shared-string index")
        return ""
    value = value_node.text
    if cell_type == "s":
        return shared_string_at(value, shared_strings)
    if cell_type == "b":
        if value not in ("0", "1"):
            raise ValueError("Invalid workbook Boolean encoding")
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
