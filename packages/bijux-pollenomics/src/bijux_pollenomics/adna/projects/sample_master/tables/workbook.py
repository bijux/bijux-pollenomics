"""Minimal XLSX row extraction for curated supplementary tables."""

from __future__ import annotations

from functools import lru_cache
from io import BytesIO
from pathlib import Path
import posixpath
import re
import zipfile

from defusedxml import ElementTree as ET  # type: ignore[import-untyped]

from ..models import _XLSX_NS

# Cached workbook bytes are bounded to avoid retaining large source archives.
_MAX_CACHED_WORKBOOK_BYTES = 8 * 1024 * 1024
_MAX_XML_BYTES = 128 * 1024 * 1024
_MAX_ARCHIVE_MEMBERS = 10_000
_MAX_CELLS = 2_000_000
_MAX_ROWS = 1_048_576
_MAX_COLUMNS = 16_384
_CELL_ADDRESS = re.compile(r"([A-Z]{1,3})([1-9][0-9]{0,6})\Z")


def _read_xlsx_member_rows(
    bundle_path: Path,
    *,
    member_name: str,
    sheet_name: str,
) -> tuple[tuple[str, ...], ...]:
    """Read a member from one observed archive generation."""
    return _read_xlsx_member_payload_rows(
        Path(bundle_path).read_bytes(), member_name=member_name, sheet_name=sheet_name
    )


def _read_xlsx_member_payload_rows(
    payload: bytes,
    *,
    member_name: str,
    sheet_name: str,
    required_member: bool = False,
) -> tuple[tuple[str, ...], ...]:
    """Read a selected member and refuse omissions of declared required evidence."""
    key = (payload, member_name, sheet_name, required_member)
    if len(payload) > _MAX_CACHED_WORKBOOK_BYTES:
        return _decode_xlsx_member_rows(*key)
    return _cached_xlsx_member_rows(key)


@lru_cache(maxsize=2)
def _cached_xlsx_member_rows(
    cache_key: tuple[bytes, str, str, bool],
) -> tuple[tuple[str, ...], ...]:
    return _decode_xlsx_member_rows(*cache_key)


def _decode_xlsx_member_rows(
    payload: bytes, member_name: str, sheet_name: str, required_member: bool
) -> tuple[tuple[str, ...], ...]:
    with zipfile.ZipFile(BytesIO(payload)) as outer:
        if member_name not in outer.namelist():
            if required_member:
                raise ValueError(f"Required workbook member is missing: {member_name}")
            return ()
        workbook_payload = _read_member(outer, member_name)
    return _read_xlsx_payload_rows(workbook_payload, sheet_name=sheet_name)


def _read_xlsx_rows(
    workbook_path: Path,
    *,
    sheet_name: str,
) -> tuple[tuple[str, ...], ...]:
    """Read from the bytes captured at this call, not file stat metadata."""
    return _read_xlsx_payload_rows(
        Path(workbook_path).read_bytes(), sheet_name=sheet_name
    )


def _read_xlsx_payload_rows(
    payload: bytes, *, sheet_name: str
) -> tuple[tuple[str, ...], ...]:
    if len(payload) > _MAX_CACHED_WORKBOOK_BYTES:
        return _decode_xlsx_rows(payload, sheet_name)
    return _cached_xlsx_rows((payload, sheet_name))


@lru_cache(maxsize=16)
def _cached_xlsx_rows(cache_key: tuple[bytes, str]) -> tuple[tuple[str, ...], ...]:
    return _decode_xlsx_rows(*cache_key)


def _decode_xlsx_rows(payload: bytes, sheet_name: str) -> tuple[tuple[str, ...], ...]:
    with zipfile.ZipFile(BytesIO(payload)) as workbook:
        relationships = _xlsx_relationships(workbook)
        shared_strings = _shared_strings_for_relationships(workbook, relationships)
        sheet_targets = _sheet_targets_for_relationships(
            workbook, relationships, sheet_name
        )
        target = sheet_targets[sheet_name]
        root = _parse_xml(_read_member(workbook, target))
        sheet_data = root.findall("a:sheetData", _XLSX_NS)
        if root.tag != f"{{{_XLSX_NS['a']}}}worksheet" or len(sheet_data) != 1:
            raise ValueError("selected XML member is not a worksheet")
        rows: list[tuple[str, ...]] = []
        allocated = 0
        for row in sheet_data[0].findall("a:row", _XLSX_NS):
            row_text = row.attrib.get("r")
            if row_text is None:
                anchors = set()
                for cell in row.findall("a:c", _XLSX_NS):
                    address = cell.attrib.get("r")
                    if address is not None:
                        match = _CELL_ADDRESS.fullmatch(address)
                        if match is None:
                            raise ValueError("invalid worksheet cell address")
                        anchors.add(int(match.group(2)))
                if len(anchors) != 1:
                    raise ValueError("worksheet row lacks a unique address anchor")
                row_number = anchors.pop()
            elif re.fullmatch(r"[1-9][0-9]{0,6}", row_text):
                row_number = int(row_text)
            else:
                raise ValueError("invalid worksheet row address")
            if row_number > _MAX_ROWS:
                raise ValueError("invalid worksheet row address")
            if row_number <= len(rows):
                raise ValueError("duplicate or unordered worksheet row")
            rows.extend([()] * (row_number - len(rows) - 1))
            values: list[str] = []
            previous_column = 0
            seen: set[int] = set()
            for cell in row.findall("a:c", _XLSX_NS):
                address = cell.attrib.get("r")
                if address is None:
                    column = previous_column + 1
                else:
                    match = _CELL_ADDRESS.fullmatch(address)
                    if match is None or int(match.group(2)) != row_number:
                        raise ValueError(
                            "invalid or inconsistent worksheet cell address"
                        )
                    column = 0
                    for letter in match.group(1):
                        column = column * 26 + ord(letter) - ord("A") + 1
                if column > _MAX_COLUMNS or column in seen:
                    raise ValueError("duplicate or out-of-bounds worksheet cell")
                previous_column = column
                seen.add(column)
                if column > len(values):
                    allocated += column - len(values)
                    if allocated > _MAX_CELLS:
                        raise ValueError("worksheet exceeds cell limit")
                    values.extend([""] * (column - len(values)))
                cell_type = cell.attrib.get("t")
                value_nodes = cell.findall("a:v", _XLSX_NS)
                inline_nodes = cell.findall("a:is", _XLSX_NS)
                if len(value_nodes) > 1 or len(inline_nodes) > 1:
                    raise ValueError("duplicate worksheet cell value")
                value_node = value_nodes[0] if value_nodes else None
                if cell_type == "inlineStr":
                    if value_nodes or len(inline_nodes) != 1:
                        raise ValueError("contradictory inline worksheet cell")
                    value = _rich_text(inline_nodes[0])
                elif inline_nodes:
                    raise ValueError("inline value on non-inline worksheet cell")
                elif cell_type == "s":
                    text = value_node.text if value_node is not None else None
                    if (
                        text is None
                        or re.fullmatch(r"[0-9]{1,10}", text) is None
                        or int(text) >= len(shared_strings)
                    ):
                        raise ValueError("invalid shared string index")
                    value = shared_strings[int(text)]
                elif value_node is None or value_node.text is None:
                    value = ""
                else:
                    value = value_node.text.strip()
                values[column - 1] = value
            rows.append(tuple(values))
    return tuple(rows)


def clear_workbook_caches() -> None:
    """Discard decoded source workbooks after an acquisition refresh."""
    _cached_xlsx_rows.cache_clear()
    _cached_xlsx_member_rows.cache_clear()


def _xlsx_relationships(workbook: zipfile.ZipFile) -> dict:
    root = _parse_xml(_read_member(workbook, "xl/_rels/workbook.xml.rels"))
    rel_map = {}
    for rel in root.findall("p:Relationship", _XLSX_NS):
        rel_id = rel.attrib["Id"]
        if rel_id in rel_map:
            raise ValueError("duplicate workbook relationship")
        rel_map[rel_id] = rel
    return rel_map


def _xlsx_shared_strings(workbook: zipfile.ZipFile) -> tuple[str, ...]:
    return _shared_strings_for_relationships(workbook, _xlsx_relationships(workbook))


def _shared_strings_for_relationships(
    workbook: zipfile.ZipFile, relationships: dict
) -> tuple[str, ...]:
    targets = [
        rel
        for rel in relationships.values()
        if rel.attrib.get("Type")
        == "http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings"
    ]
    if len(targets) > 1:
        raise ValueError("duplicate shared string relationships")
    if not targets:
        return ()
    root = _parse_xml(_read_member(workbook, _relationship_target(targets[0])))
    if root.tag != f"{{{_XLSX_NS['a']}}}sst":
        raise ValueError("selected XML member is not a shared string table")
    return tuple(_rich_text(item) for item in root.findall("a:si", _XLSX_NS))


def _xlsx_sheet_targets(workbook: zipfile.ZipFile) -> dict[str, str]:
    return _sheet_targets_for_relationships(
        workbook, _xlsx_relationships(workbook), None
    )


def _sheet_targets_for_relationships(
    workbook: zipfile.ZipFile, relationships: dict, sheet_name: str | None
) -> dict[str, str]:
    workbook_root = _parse_xml(_read_member(workbook, "xl/workbook.xml"))
    mapping: dict[str, str] = {}
    names: set[str] = set()
    sheets = workbook_root.find("a:sheets", _XLSX_NS)
    if sheets is None:
        return mapping
    for sheet in sheets:
        name = sheet.attrib["name"]
        if name in names:
            raise ValueError("duplicate worksheet name")
        names.add(name)
        if sheet_name is not None and name != sheet_name:
            continue
        relationship_id = sheet.attrib[
            "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
        ]
        relationship = relationships[relationship_id]
        if (
            sheet_name is not None
            and relationship.attrib.get("Type")
            != "http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"
        ):
            raise ValueError("invalid worksheet relationship type")
        path = _relationship_target(relationship)
        mapping[name] = path
    return mapping


def _relationship_target(rel) -> str:
    target = rel.attrib["Target"]
    if rel.attrib.get("TargetMode") == "External" or "\\" in target:
        raise ValueError("external workbook relationship")
    path = posixpath.normpath(
        target.lstrip("/") if target.startswith("/") else f"xl/{target}"
    )
    if not path.startswith("xl/") or not path.endswith(".xml"):
        raise ValueError("invalid workbook relationship")
    return path


def _read_member(archive: zipfile.ZipFile, name: str) -> bytes:
    entries = archive.infolist()
    if len(entries) > _MAX_ARCHIVE_MEMBERS:
        raise ValueError("archive exceeds member limit")
    members = [member for member in entries if member.filename == name]
    if len(members) != 1:
        raise ValueError(f"missing or duplicated archive member: {name}")
    if members[0].file_size > _MAX_XML_BYTES:
        raise ValueError(f"archive member exceeds size limit: {name}")
    return archive.read(members[0])


def _parse_xml(payload: bytes):
    """Reject DTDs and entities before XML becomes source evidence."""
    return ET.fromstring(
        payload, forbid_dtd=True, forbid_entities=True, forbid_external=True
    )


def _rich_text(element) -> str:
    """Read visible text and runs, excluding phonetic guide annotations."""
    namespace = _XLSX_NS["a"]
    parts = []
    for child in element:
        if child.tag == f"{{{namespace}}}t":
            parts.append(child.text or "")
        elif child.tag == f"{{{namespace}}}r":
            parts.extend(node.text or "" for node in child.findall("a:t", _XLSX_NS))
    return "".join(parts)
