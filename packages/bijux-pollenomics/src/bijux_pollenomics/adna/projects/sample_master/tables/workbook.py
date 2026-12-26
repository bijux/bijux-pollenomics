"""Minimal XLSX row extraction for curated supplementary tables."""

from __future__ import annotations

from functools import lru_cache
from io import BytesIO
from pathlib import Path
import zipfile

from defusedxml import ElementTree as ET  # type: ignore[import-untyped]

from ..models import _XLSX_NS

# Cached workbook bytes are bounded to avoid retaining large source archives.
_MAX_CACHED_WORKBOOK_BYTES = 8 * 1024 * 1024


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
    payload: bytes, *, member_name: str, sheet_name: str
) -> tuple[tuple[str, ...], ...]:
    """Read one member from a bundle captured by the caller."""
    if len(payload) > _MAX_CACHED_WORKBOOK_BYTES:
        return _decode_xlsx_member_rows(payload, member_name, sheet_name)
    return _cached_xlsx_member_rows((payload, member_name, sheet_name))


@lru_cache(maxsize=2)
def _cached_xlsx_member_rows(
    cache_key: tuple[bytes, str, str],
) -> tuple[tuple[str, ...], ...]:
    return _decode_xlsx_member_rows(*cache_key)


def _decode_xlsx_member_rows(
    payload: bytes, member_name: str, sheet_name: str
) -> tuple[tuple[str, ...], ...]:
    try:
        with zipfile.ZipFile(BytesIO(payload)) as outer:
            if member_name not in outer.namelist():
                return ()
            workbook_payload = outer.read(member_name)
        return _read_xlsx_payload_rows(workbook_payload, sheet_name=sheet_name)
    except (KeyError, ValueError, zipfile.BadZipFile):
        return ()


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
        shared_strings = _xlsx_shared_strings(workbook)
        sheet_targets = _xlsx_sheet_targets(workbook)
        target = sheet_targets[sheet_name]
        root = ET.fromstring(workbook.read(target))
        rows = []
        for row in root.findall(".//a:sheetData/a:row", _XLSX_NS):
            values: list[str] = []
            for cell in row.findall("a:c", _XLSX_NS):
                cell_type = cell.attrib.get("t")
                value_node = cell.find("a:v", _XLSX_NS)
                if value_node is None or value_node.text is None:
                    values.append("")
                elif cell_type == "s":
                    values.append(shared_strings[int(value_node.text)])
                else:
                    values.append(value_node.text.strip())
            rows.append(tuple(values))
    return tuple(rows)


def clear_workbook_caches() -> None:
    """Discard decoded source workbooks after an acquisition refresh."""
    _cached_xlsx_rows.cache_clear()
    _cached_xlsx_member_rows.cache_clear()


def _xlsx_shared_strings(workbook: zipfile.ZipFile) -> tuple[str, ...]:
    if "xl/sharedStrings.xml" not in workbook.namelist():
        return ()
    root = ET.fromstring(workbook.read("xl/sharedStrings.xml"))
    strings = []
    for item in root.findall("a:si", _XLSX_NS):
        texts = [node.text or "" for node in item.iterfind(".//a:t", _XLSX_NS)]
        strings.append("".join(texts))
    return tuple(strings)


def _xlsx_sheet_targets(workbook: zipfile.ZipFile) -> dict[str, str]:
    workbook_root = ET.fromstring(workbook.read("xl/workbook.xml"))
    rels_root = ET.fromstring(workbook.read("xl/_rels/workbook.xml.rels"))
    rel_map = {
        rel.attrib["Id"]: rel.attrib["Target"]
        for rel in rels_root.findall("p:Relationship", _XLSX_NS)
    }
    mapping: dict[str, str] = {}
    sheets = workbook_root.find("a:sheets", _XLSX_NS)
    if sheets is None:
        return mapping
    for sheet in sheets:
        relationship_id = sheet.attrib[
            "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
        ]
        mapping[sheet.attrib["name"]] = f"xl/{rel_map[relationship_id]}"
    return mapping
