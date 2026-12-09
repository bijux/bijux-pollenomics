"""Capture and validate the LandClim I workbook consumed by the map importer."""

from pathlib import Path

from bijux_pollenomics.collection.intake.workbooks import (
    CapturedWorkbook,
    list_xlsx_sheet_names,
    read_xlsx_sheet_rows,
)

from .values import _nonzero_underflow

_MAX_WORKBOOK_BYTES = 32 * 1024 * 1024


def capture_landclim_i_workbook(path: Path) -> CapturedWorkbook:
    """Validate all labelled uncertainty rows in the bytes supplied to the importer.

    Validation includes rows outside the selected geographic support. The compressed
    workbook is limited to 32 MiB; this is not a decompression or runtime limit.
    """
    from . import (
        _LANDCLIM_I_MEAN_SUFFIX,
        _LANDCLIM_I_STANDARD_ERROR_SUFFIX,
        _landclim_i_header_index,
        clean_optional_text,
        parse_float,
    )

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
        if errors not in names:
            continue
        rows = read_xlsx_sheet_rows(workbook, errors)
        if len(rows) < 3:
            continue
        index = _landclim_i_header_index(rows)
        headers = rows[index]
        for row in rows[index + 1 :]:
            if len(row) <= 2 or not clean_optional_text(row[2]):
                continue
            for column in range(4, min(len(headers), len(row))):
                if not clean_optional_text(headers[column]):
                    continue
                token = clean_optional_text(row[column])
                if _nonzero_underflow(token, parse_float(token)):
                    raise ValueError("LandClim I uncertainty token underflow")
    return workbook
