"""Capture and validate the LandClim I workbook consumed by the map importer."""

from io import BytesIO
import math
from pathlib import Path
import re
from zipfile import ZipFile

from defusedxml import ElementTree  # type: ignore[import-untyped]

from bijux_pollenomics.collection.intake.workbooks import (
    SPREADSHEET_NS,
    CapturedWorkbook,
    list_xlsx_sheet_names,
    load_sheet_targets,
    read_xlsx_sheet_rows,
)

from .values import _nonzero_underflow

_MAX_WORKBOOK_BYTES = 32 * 1024 * 1024
_DECIMAL_TOKEN = re.compile(
    r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z"
)


def validate_landclim_i_sheet(
    rows: list[list[str]],
    *,
    source: Path | CapturedWorkbook,
    sheet: str,
    uncertainty: bool,
) -> tuple[str, ...]:
    """Validate declared numeric cells before omitted values can be paired away."""
    from . import _landclim_i_header_index, clean_optional_text, parse_float

    try:
        header_index = _landclim_i_header_index(rows)
    except ValueError as error:
        raise ValueError(f"{error} in sheet {sheet}") from error
    headers = rows[header_index]
    declared = tuple(
        clean_optional_text(item) for item in headers[4:] if clean_optional_text(item)
    )
    if not declared:
        raise ValueError(f"LandClim I sheet {sheet} has no declared value fields")
    for ordinal, row in enumerate(rows[header_index + 1 :], header_index + 2):
        if len(row) <= 2 or not clean_optional_text(row[2]):
            continue
        for column in range(4, len(row)):
            if (
                column >= len(headers) or not clean_optional_text(headers[column])
            ) and clean_optional_text(row[column]):
                row_location = _sheet_row_location(source, sheet, ordinal)
                raise ValueError(
                    f"LandClim I undeclared value in sheet {sheet}, {row_location}, column {column + 1}"
                )
        for column in range(4, len(headers)):
            field = clean_optional_text(headers[column])
            if not field:
                continue
            token = clean_optional_text(row[column]) if column < len(row) else ""
            if token in ("", "No data"):
                continue
            try:
                value = parse_float(token)
            except ValueError:
                value = None
            kind = "uncertainty" if uncertainty else "mean"
            reason = None
            if not _DECIMAL_TOKEN.fullmatch(token):
                reason = "invalid numeric token"
            elif _nonzero_underflow(token, value):
                reason = "underflow"
            elif value is None or not math.isfinite(value):
                reason = "invalid numeric token"
            elif uncertainty and value < 0:
                reason = "negative value"
            if reason:
                row_location = _sheet_row_location(source, sheet, ordinal)
                raise ValueError(
                    f"LandClim I {kind} token {reason} in sheet {sheet}, "
                    f"{row_location}, field {field}"
                )
    return declared


def _sheet_row_location(
    source: Path | CapturedWorkbook, sheet: str, ordinal: int
) -> str:
    payload = (
        BytesIO(source.payload) if isinstance(source, CapturedWorkbook) else source
    )
    with ZipFile(payload) as workbook:
        document = ElementTree.fromstring(
            workbook.read(load_sheet_targets(workbook)[sheet])
        )
    rows = document.findall("main:sheetData/main:row", SPREADSHEET_NS)
    identifier = rows[ordinal - 1].get("r", "") if ordinal <= len(rows) else ""
    if identifier.isascii() and identifier.isdecimal() and int(identifier) > 0:
        return f"row {identifier}"
    return f"row ordinal {ordinal}"


def capture_landclim_i_workbook(path: Path) -> CapturedWorkbook:
    """Capture and validate labelled source rows before selecting geographic support.

    The compressed workbook is limited to 32 MiB; this is not a decompression
    or runtime limit.
    """
    from . import _LANDCLIM_I_MEAN_SUFFIX, _LANDCLIM_I_STANDARD_ERROR_SUFFIX

    with path.open("rb") as source:
        payload = source.read(_MAX_WORKBOOK_BYTES + 1)
    if len(payload) > _MAX_WORKBOOK_BYTES:
        raise ValueError("LandClim I workbook exceeds the supported capture size")
    workbook = CapturedWorkbook(path.name, payload)
    names = list_xlsx_sheet_names(workbook)
    for sheet in names:
        if not sheet.endswith(_LANDCLIM_I_MEAN_SUFFIX):
            continue
        errors = (
            sheet.removesuffix(_LANDCLIM_I_MEAN_SUFFIX)
            + _LANDCLIM_I_STANDARD_ERROR_SUFFIX
        )
        means = read_xlsx_sheet_rows(workbook, sheet)
        if len(means) < 3:
            raise ValueError(f"LandClim I mean sheet {sheet} is missing data rows")
        mean_fields = validate_landclim_i_sheet(
            means, source=workbook, sheet=sheet, uncertainty=False
        )
        if errors not in names:
            raise ValueError(
                f"LandClim I standard-error sheet {errors} is missing for {sheet}"
            )
        rows = read_xlsx_sheet_rows(workbook, errors)
        if len(rows) < 3:
            raise ValueError(
                f"LandClim I standard-error sheet {errors} is missing data rows"
            )
        error_fields = validate_landclim_i_sheet(
            rows, source=workbook, sheet=errors, uncertainty=True
        )
        if set(mean_fields) != set(error_fields):
            raise ValueError(
                f"LandClim I declared fields differ between sheets {sheet} and {errors}: "
                f"missing={sorted(set(mean_fields) - set(error_fields))}, "
                f"unexpected={sorted(set(error_fields) - set(mean_fields))}"
            )
    return workbook
