"""Bounded, non-evaluating reader for the exact ROOTSI metadata workbook."""

from __future__ import annotations

import io
from pathlib import PurePosixPath
import re
import stat
from typing import IO, Protocol, cast
import unicodedata
from zipfile import BadZipFile, ZipFile, ZipInfo

from defusedxml import ElementTree as ET  # type: ignore[import-untyped]

from ...intake.bounded_workbooks import (
    column_index_from_reference,
    shared_string_at,
    worksheet_display_text,
)
from ..quarantine import IntakeRefusal

_MAIN_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_CELL_REFERENCE = re.compile(r"(?P<column>[A-Z]{1,3})(?P<row>[1-9][0-9]{0,6})")
_FORBIDDEN_PARTS = ("vbaproject.bin", "/embeddings/", "/externallinks/")
_MAXIMUM_MEMBERS = 1_000
_MAXIMUM_MEMBER_BYTES = 16_000_000
_MAXIMUM_EXPANDED_BYTES = 32_000_000
_MAXIMUM_COMPRESSION_RATIO = 100.0
_BUFFER_BYTES = 1024 * 1024


class _XmlElement(Protocol):
    """Structural element surface returned by the hardened XML parser."""

    text: str | None

    def find(self, path: str) -> _XmlElement | None: ...

    def findall(self, path: str) -> list[_XmlElement]: ...

    def get(self, key: str, default: str | None = None) -> str | None: ...


def _canonical_path(name: str) -> str:
    normalized = name.replace("\\", "/")
    path = PurePosixPath(normalized)
    if not normalized or path.is_absolute() or ".." in path.parts:
        raise IntakeRefusal("unsafe_workbook_path", name)
    if path.parts and path.parts[0].endswith(":"):
        raise IntakeRefusal("unsafe_workbook_path", name)
    return unicodedata.normalize("NFC", path.as_posix()).casefold()


def _validate_parts(infos: list[ZipInfo]) -> dict[str, ZipInfo]:
    if len(infos) > _MAXIMUM_MEMBERS:
        raise IntakeRefusal("workbook_member_limit", str(len(infos)))
    expanded = sum(info.file_size for info in infos)
    if expanded > _MAXIMUM_EXPANDED_BYTES:
        raise IntakeRefusal("workbook_expanded_size_limit", str(expanded))
    names = [info.filename for info in infos]
    if len(set(names)) != len(names):
        raise IntakeRefusal("duplicate_workbook_member", "member names repeat")
    canonical_paths = [_canonical_path(name) for name in names]
    if len(set(canonical_paths)) != len(canonical_paths):
        raise IntakeRefusal(
            "colliding_workbook_member", "normalized member names repeat"
        )
    for info, canonical in zip(infos, canonical_paths, strict=True):
        canonical_locator = f"/{canonical}"
        if any(marker in canonical_locator for marker in _FORBIDDEN_PARTS):
            raise IntakeRefusal("active_workbook_content", info.filename)
        unix_mode = (info.external_attr >> 16) & 0xFFFF
        file_type = stat.S_IFMT(unix_mode)
        if stat.S_ISLNK(unix_mode):
            raise IntakeRefusal("workbook_symlink", info.filename)
        if file_type and not (stat.S_ISREG(unix_mode) or stat.S_ISDIR(unix_mode)):
            raise IntakeRefusal("workbook_special_file", info.filename)
        if info.flag_bits & 1:
            raise IntakeRefusal("encrypted_workbook_member", info.filename)
        if info.file_size > _MAXIMUM_MEMBER_BYTES:
            raise IntakeRefusal("workbook_member_size_limit", info.filename)
        compressed = max(info.compress_size, 1)
        if info.file_size / compressed > _MAXIMUM_COMPRESSION_RATIO:
            raise IntakeRefusal("workbook_compression_ratio_limit", info.filename)
    return dict(zip(names, infos, strict=True))


def _read_part(archive: ZipFile, info: ZipInfo) -> bytes:
    result = io.BytesIO()
    copied = 0
    with archive.open(info) as source:
        while chunk := source.read(_BUFFER_BYTES):
            copied += len(chunk)
            if copied > info.file_size or copied > _MAXIMUM_MEMBER_BYTES:
                raise IntakeRefusal("workbook_output_size_limit", info.filename)
            result.write(chunk)
    if copied != info.file_size:
        raise IntakeRefusal("workbook_output_size_mismatch", info.filename)
    return result.getvalue()


def _parse_xml_part(payload: bytes, *, part_name: str) -> _XmlElement:
    try:
        return cast(_XmlElement, ET.fromstring(payload, forbid_dtd=True))
    except (
        ET.DTDForbidden,
        ET.EntitiesForbidden,
        ET.ExternalReferenceForbidden,
    ) as exc:
        raise IntakeRefusal("unsafe_workbook_xml", part_name) from exc
    except ET.ParseError as exc:
        raise IntakeRefusal("malformed_workbook_xml", part_name) from exc


def _shared_strings(archive: ZipFile, parts: dict[str, ZipInfo]) -> tuple[str, ...]:
    name = "xl/sharedStrings.xml"
    info = parts.get(name)
    if info is None:
        return ()
    root = _parse_xml_part(_read_part(archive, info), part_name=name)
    return tuple(worksheet_display_text(item) for item in root.findall(f"{_MAIN_NS}si"))


def _cell_value(cell: _XmlElement, shared: tuple[str, ...]) -> str | None:
    if cell.find(f"{_MAIN_NS}f") is not None:
        raise IntakeRefusal("workbook_formula_not_supported", cell.get("r") or "?")
    value = cell.find(f"{_MAIN_NS}v")
    raw = value.text if value is not None else None
    if cell.get("t") == "inlineStr":
        inline = cell.find(f"{_MAIN_NS}is")
        return worksheet_display_text(inline) if inline is not None else None
    if cell.get("t") == "s":
        if raw is None:
            raise IntakeRefusal("invalid_shared_string_reference", "missing index")
        try:
            return shared_string_at(raw, shared)
        except ValueError as exc:
            raise IntakeRefusal("invalid_shared_string_reference", raw) from exc
    return raw


def read_first_worksheet(stream: IO[bytes]) -> tuple[dict[str, str | None], ...]:
    """Read source cell text from an already identity-bound stream."""
    try:
        stream.seek(0)
        with ZipFile(stream) as archive:
            parts = _validate_parts(archive.infolist())
            shared = _shared_strings(archive, parts)
            sheet_name = "xl/worksheets/sheet1.xml"
            info = parts.get(sheet_name)
            if info is None:
                raise IntakeRefusal("metadata_worksheet_missing", sheet_name)
            root = _parse_xml_part(_read_part(archive, info), part_name=sheet_name)
    except BadZipFile as exc:
        raise IntakeRefusal("invalid_ooxml_workbook", str(exc)) from exc
    rows: list[dict[str, str | None]] = []
    seen_rows: set[int] = set()
    for row in root.findall(f".//{_MAIN_NS}row"):
        values: dict[str, str | None] = {}
        row_reference = row.get("r")
        if (
            row_reference is not None
            and re.fullmatch(r"[1-9][0-9]{0,6}", row_reference) is None
        ):
            raise IntakeRefusal("invalid_worksheet_row", row_reference)
        row_number = int(row_reference) if row_reference is not None else None
        if row_number is not None and row_number > 1_048_576:
            raise IntakeRefusal("invalid_worksheet_row", row_reference or "")
        for cell in row.findall(f"{_MAIN_NS}c"):
            reference = cell.get("r") or ""
            match = _CELL_REFERENCE.fullmatch(reference)
            if match is None:
                raise IntakeRefusal("invalid_cell_reference", reference)
            try:
                column_index_from_reference(reference)
            except ValueError as exc:
                raise IntakeRefusal("invalid_cell_reference", reference) from exc
            cell_row = int(match.group("row"))
            if row_number is None:
                row_number = cell_row
            if cell_row != row_number:
                raise IntakeRefusal("invalid_cell_reference", reference)
            column = match.group("column")
            if column in values:
                raise IntakeRefusal("duplicate_cell_reference", reference)
            values[column] = _cell_value(cell, shared)
        if row_number is not None:
            if row_number in seen_rows:
                raise IntakeRefusal("duplicate_worksheet_row", str(row_number))
            seen_rows.add(row_number)
        rows.append(values)
    return tuple(rows)
