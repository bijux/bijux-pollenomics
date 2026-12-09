"""Nonspatial inventory of the retained Marquer workbook.

Workbook rows are read from one authenticated immutable capture. The owner-file
hash does not authenticate already-loaded code. Inferred support is not an authoritative polygon or a
country assignment. Empty mean mappings are retained as unavailable values.
"""

from __future__ import annotations

from collections import defaultdict
import hashlib
from pathlib import Path
import re
from typing import Any, cast

from ....intake.workbooks import (
    CapturedWorkbook,
)
from ....intake.workbooks import (
    read_xlsx_sheet_rows_bytes as _read_xlsx_sheet_rows_bytes,
)
from . import _require_uncertainty_pair, clean_optional_text, marquer
from . import read_xlsx_sheet_rows as read_xlsx_sheet_rows

_WORKBOOK_SHA256 = "d3076ebfc87a9a8f4bfa08698e49e95bf7c307a89990d1825f1d1ccddf719a05"
_WORKBOOK_BYTES = 401595
_OWNER_SHA256 = "405b57e9e6279447973a8c913cbd347602dace0c0b08b4ed674b006426cfb108"


def inventory_marquer_workbook(
    path: Path | CapturedWorkbook, *, source_literals: bool = False
) -> dict[str, Any]:
    """Account for one pinned workbook capture and paired source rows."""
    if isinstance(path, CapturedWorkbook):
        capture = path
    else:
        with path.open("rb") as stream:
            payload = stream.read(_WORKBOOK_BYTES + 1)
        capture = CapturedWorkbook(path.name, payload)
    if (
        len(capture.payload) != _WORKBOOK_BYTES
        or hashlib.sha256(capture.payload).hexdigest() != _WORKBOOK_SHA256
    ):
        raise ValueError("Marquer workbook identity mismatch")
    if hashlib.sha256(Path(marquer.__file__).read_bytes()).hexdigest() != _OWNER_SHA256:
        raise ValueError("Marquer owner identity mismatch")
    refused: dict[str, str] = {}
    geometries = marquer._marquer_cell_geometries(cast(Path, capture), refused=refused)
    metadata_rows: dict[str, list[int]] = defaultdict(list)
    metadata_coordinates: dict[str, list[dict[str, object]]] = defaultdict(list)
    conflicting_longitudes: set[str] = set()
    cell = ""
    for number, row in enumerate(read_xlsx_sheet_rows(capture, "Metadata")[1:], 2):
        if row and row[0].strip():
            cell = re.sub(r"\D", "", row[0])
        if cell and len(row) > 4 and row[3].strip() and row[4].strip():
            metadata_rows[cell].append(number)
            longitude = row[4].strip().upper()
            conflict = longitude.startswith("-") and longitude.endswith("E")
            if conflict:
                conflicting_longitudes.add(cell)
            metadata_coordinates[cell].append(
                {
                    "locator": {"sheet": "Metadata", "row": number},
                    "latitude": row[3],
                    "longitude": row[4],
                    "longitude_sign_hemisphere_conflict": conflict,
                }
            )
    if set(metadata_rows) != set(geometries) | set(refused):
        raise ValueError("Marquer metadata and support identities differ")
    grids = [
        {
            "cell_id": key,
            "metadata_rows": metadata_rows[key],
            "source_coordinates": metadata_coordinates[key],
            "geometry_status": (
                "refused"
                if key in refused
                else "inferred_with_coordinate_conflict"
                if key in conflicting_longitudes
                else "inferred"
            ),
            "inferred_geometry": geometries.get(key),
            "reason": refused.get(key),
        }
        for key in sorted(metadata_rows, key=int)
    ]
    windows: dict[str, dict[str, object]] = {}
    for number, row in enumerate(
        read_xlsx_sheet_rows(capture, "Code time windows")[1:], 2
    ):
        if len(row) < 2 or not row[0].strip() or not row[1].strip():
            continue
        label, code = row[0].strip(), row[1].strip()
        if code in windows:
            raise ValueError("Marquer repeated window code")
        windows[code] = {
            "code": code,
            "source_label": label,
            "locator": {"sheet": "Code time windows", "row": number},
        }
    means = read_xlsx_sheet_rows(capture, "REVEALS 36GCs")
    errors = read_xlsx_sheet_rows(capture, "SE_REVEALS 36GCs")
    if not means or not errors or means[0] != errors[0]:
        raise ValueError("Marquer estimate and error headers differ")

    def index(rows: list[list[str]]) -> dict[str, tuple[int, list[str]]]:
        result: dict[str, tuple[int, list[str]]] = {}
        for number, row in enumerate(rows[1:], 2):
            if not row or not row[0].strip():
                continue
            key = row[0].strip()
            if key in result or any(v.strip() for v in row[len(rows[0]) :]):
                raise ValueError("Marquer duplicate or overlong record")
            result[key] = (number, row)
        return result

    mean_rows, error_rows = index(means), index(errors)
    if set(mean_rows) != set(error_rows):
        raise ValueError("Marquer paired record identities differ")
    records: list[dict[str, Any]] = []
    for key, (number, row) in mean_rows.items():
        match = re.fullmatch(r"GC(\d+)-(\d+)", key)
        if match is None or match[1] not in metadata_rows or match[2] not in windows:
            raise ValueError("Marquer record has unknown grid or window")
        error_number, error_row = error_rows[key]
        values = marquer._marquer_numeric_values(means[0], row)
        uncertainty = marquer._marquer_numeric_values(errors[0], error_row)
        _require_uncertainty_pair(
            values, uncertainty, dataset_id="900966", record_id=key
        )
        records.append(
            {
                "record_id": key,
                "cell_id": match[1],
                "window_code": match[2],
                "mean_locator": {"sheet": "REVEALS 36GCs", "row": number},
                "error_locator": {"sheet": "SE_REVEALS 36GCs", "row": error_number},
                "means": values,
                "standard_errors": uncertainty,
            }
        )
    expected = {(grid, window) for grid in metadata_rows for window in windows}
    actual = {(row["cell_id"], row["window_code"]) for row in records}
    if len(records) != len(actual) or actual != expected:
        raise ValueError("Marquer grid and window records are incomplete")
    if source_literals:
        payload = capture.payload
        literal_sheets = {
            sheet: _read_xlsx_sheet_rows_bytes(payload, sheet)
            for sheet in ("REVEALS 36GCs", "SE_REVEALS 36GCs")
        }
        for record in records:
            literals: dict[str, dict[str, dict[str, object]]] = {}
            for field, locator_name in (
                ("means", "mean_locator"),
                ("standard_errors", "error_locator"),
            ):
                locator = record[locator_name]
                sheet = literal_sheets[locator["sheet"]]
                row = sheet[locator["row"] - 1]
                if not row or row[0].strip() != record["record_id"]:
                    raise ValueError("Marquer literal row identity differs")
                if marquer._marquer_numeric_values(sheet[0], row) != record[field]:
                    raise ValueError("Marquer literal population or value differs")
                tokens: dict[str, dict[str, object]] = {}
                for column, header in enumerate(sheet[0][1:], start=2):
                    label = clean_optional_text(header)
                    if label not in record[field]:
                        continue
                    token = row[column - 1] if column <= len(row) else ""
                    if (
                        not token
                        or float(token) != record[field][label]
                        or label in tokens
                    ):
                        raise ValueError("Marquer literal differs from selected value")
                    tokens[label] = {"value": token, "column": column}
                if set(tokens) != set(record[field]):
                    raise ValueError("Marquer literal population differs")
                literals[field] = tokens
            record["source_literals"] = literals
    return {
        "schema": "marquer-source-inventory-v1",
        "dataset_doi": "https://doi.org/10.1594/PANGAEA.900966",
        "attribution": "Marquer et al. (2019), PANGAEA dataset 900966",
        "license": "CC BY 4.0",
        "value_unit": "proportion_of_grid_cell",
        "unit_source": "https://doi.pangaea.de/10.1594/PANGAEA.900966",
        "window_semantics": "source windows in years BP, not continuous observations",
        "geometry_semantics": (
            "Inferred support uses the existing parser, which follows a negative sign "
            "when a longitude also ends in E; source coordinates and conflicts are "
            "retained. No inferred geometry is an authoritative boundary."
        ),
        "workbook_sha256": _WORKBOOK_SHA256,
        "owner_sha256": _OWNER_SHA256,
        "grids": grids,
        "windows": list(windows.values()),
        "records": records,
    }
