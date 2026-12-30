"""Retain native publication-row addresses before country or model selection."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile

from ...intake.bounded_workbooks import (
    CELL_REFERENCE_PATTERN,
    SPREADSHEET_NS,
    cell_value,
    column_index_from_reference,
    load_shared_strings,
    load_sheet_targets,
    read_workbook_xml,
)

RECEIPT_SHA256 = "c2a34ecfc5fc83a811b9a7d84eb3ff4d44edce403f1c06d3de9cc43048ddf80e"
WORKSHEETS = (
    ("897303", "landclim_i_land_cover_types.xlsx", "SiteData", 2),
    ("897303", "landclim_i_plant_functional_types.xlsx", "Site Data", 2),
    ("900966", "marquer_2017_reveals_taxa_grid_cells.xlsx", "Metadata", 1),
    ("937075", "landclim_ii_site_metadata.xlsx", "LANDCLIMII metadata file", 1),
)


@dataclass(frozen=True)
class PublicationRow:
    """A worksheet address and native cells, without an observation claim."""

    edition: str
    workbook: str
    workbook_sha256: str
    worksheet: str
    worksheet_row: int
    cells: tuple[tuple[str, str], ...]
    formats: tuple[tuple[str, str], ...]
    header_cells: tuple[tuple[int, tuple[tuple[str, str], ...]], ...] = ()

    @property
    def source_id(self) -> str:
        """Return the edition-qualified original worksheet locator."""
        return f"{self.edition}:{self.workbook}#{self.worksheet}!{self.worksheet_row}"


def native_sheet(
    payload: bytes, sheet: str, *, include_formats: bool = True
) -> tuple[tuple[int, dict[str, str], dict[str, str]], ...]:
    """Read exact cell addresses and display formats from identified bytes.

    Display formats are presentation evidence, not measurement accuracy. Row
    numbers come from native addresses rather than enumeration of present rows.
    """
    with ZipFile(BytesIO(payload)) as archive:
        target = load_sheet_targets(archive).get(sheet)
        if target is None:
            raise ValueError(f"Publication worksheet is absent: {sheet}")
        shared = load_shared_strings(archive)
        if include_formats:
            styles = read_workbook_xml(archive, "xl/styles.xml")
            custom = {
                item.get("numFmtId"): item.get("formatCode", "")
                for item in styles.findall("main:numFmts/main:numFmt", SPREADSHEET_NS)
            }
            formats = [
                custom.get(item.get("numFmtId"), f"builtin:{item.get('numFmtId')}")
                for item in styles.findall("main:cellXfs/main:xf", SPREADSHEET_NS)
            ]
        document = read_workbook_xml(archive, target)
        rows = []
        seen: set[int] = set()
        for row in document.findall("main:sheetData/main:row", SPREADSHEET_NS):
            reference = row.get("r", "")
            if (
                re.fullmatch(r"[1-9][0-9]{0,6}", reference) is None
                or int(reference) > 1_048_576
            ):
                raise ValueError("Publication worksheet row address is invalid")
            number = int(reference)
            if number in seen:
                raise ValueError("Publication worksheet row address repeats")
            seen.add(number)
            values: dict[str, str] = {}
            display: dict[str, str] = {}
            for cell in row.findall("main:c", SPREADSHEET_NS):
                match = CELL_REFERENCE_PATTERN.fullmatch(cell.get("r", ""))
                if match is None or int(match.group(2)) != number:
                    raise ValueError("Publication cell and row addresses differ")
                column_index_from_reference(cell.get("r", ""))
                column = match.group(1)
                if column in values or cell.find("main:f", SPREADSHEET_NS) is not None:
                    raise ValueError("Publication cell is repeated or formula-derived")
                values[column] = cell_value(cell, shared)
                if include_formats:
                    style = cell.get("s", "0")
                    if not style.isdigit() or int(style) >= len(formats):
                        raise ValueError("Publication display format is invalid")
                    display[column] = formats[int(style)]
            rows.append((number, values, display))
    return tuple(rows)


def read_publication_rows(
    raw_directory: Path, predecessor_receipt: Path
) -> tuple[PublicationRow, ...]:
    """Read all retained edition rows through the pinned raw receipt contract."""
    from .collection.receipt.predecessor import capture_receipt_views
    from .collection.receipt.validation import validate_landclim_raw_receipt
    from .study_inventory import read_landclim_study_successor_inventory

    receipt = (raw_directory / "landclim_sources.json").read_bytes()
    if hashlib.sha256(receipt).hexdigest() != RECEIPT_SHA256:
        raise ValueError("Publication source edition changed; review its denominator")
    validate_landclim_raw_receipt(raw_directory)
    view = capture_receipt_views(raw_directory, predecessor_receipt).successor
    study = read_landclim_study_successor_inventory(
        raw_directory, predecessor_receipt=predecessor_receipt
    )
    assets = {item["filename"]: item for item in json.loads(receipt)["assets"]}
    output: list[PublicationRow] = []
    for edition, filename, sheet, headers in WORKSHEETS:
        payload = view.asset(filename)
        digest = hashlib.sha256(payload).hexdigest()
        if digest != assets[filename]["sha256"]:
            raise ValueError("Publication workbook differs from its source receipt")
        output.extend(publication_records(payload, edition, filename, sheet, headers))
    ii = [row for row in output if row.edition == "937075"]
    if tuple(row.worksheet_row for row in ii) != tuple(
        row.worksheet_row for row in study.records
    ):
        raise ValueError("Publication row addresses differ from the governed inventory")
    if len({row.source_id for row in output}) != len(output):
        raise ValueError("Publication source identity repeats")
    validate_landclim_raw_receipt(raw_directory)
    return tuple(output)


def publication_records(
    payload: bytes, edition: str, workbook: str, sheet: str, header_rows: int
) -> tuple[PublicationRow, ...]:
    """Retain every nonempty source row, including a missing sequence or name."""
    digest = hashlib.sha256(payload).hexdigest()
    rows = native_sheet(payload, sheet)
    headers = tuple(
        (number, tuple(values.items()))
        for number, values, _ in rows
        if number <= header_rows
    )
    return tuple(
        PublicationRow(
            edition,
            workbook,
            digest,
            sheet,
            number,
            tuple(values.items()),
            tuple(formats.items()),
            headers,
        )
        for number, values, formats in rows
        if number > header_rows and any(value.strip() for value in values.values())
    )
