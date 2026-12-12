"""LandClim I workbook temporal-grid extraction."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
import re
from xml.etree import ElementTree
from zipfile import ZipFile

from bijux_pollenomics.collection.intake.workbooks import (
    SPREADSHEET_NS,
    load_sheet_targets,
)

from .landclim_i_cells import merge_cell_group, physical_cell_key, read_error_cells
from .landclim_i_source import validate_landclim_i_sheet


def _require_native_row_numbers(path: Path, sheet: str) -> None:
    """Refuse lineage when worksheet row ordinals are not native row numbers."""
    with ZipFile(path) as workbook:
        targets = load_sheet_targets(workbook)
        if sheet not in targets:
            raise ValueError(f"LandClim I lineage worksheet missing: {sheet}")
        document = ElementTree.fromstring(workbook.read(targets[sheet]))
    rows = document.findall("main:sheetData/main:row", SPREADSHEET_NS)
    if any(row.get("r") != str(index) for index, row in enumerate(rows, 1)):
        raise ValueError(f"LandClim I lineage row numbers differ: {sheet}")
    for index, row in enumerate(rows, 1):
        seen: set[str] = set()
        for cell in row.findall("main:c", SPREADSHEET_NS):
            reference = cell.get("r", "")
            match = re.fullmatch(r"([A-Z]+)([1-9]\d*)", reference)
            if match is None or int(match[2]) != index or reference in seen:
                raise ValueError(f"LandClim I lineage cell references differ: {sheet}")
            seen.add(reference)


def _merge_landclim_i_time_windows(
    features: dict[tuple[str, str, str], dict[str, object]],
    path: Path,
    *,
    value_group: str,
    bbox: tuple[float, float, float, float],
    country_boundaries: Mapping[str, Mapping[str, object]],
    lineage: list[dict[str, object]] | None = None,
) -> None:
    from . import (
        _LANDCLIM_I_MEAN_SUFFIX,
        _LANDCLIM_I_STANDARD_ERROR_SUFFIX,
        _landclim_i_header_index,
        _numeric_values,
        _polygon_center,
        _require_uncertainty_pair,
        clean_optional_text,
        grid_geometry_from_nw_cell_label,
        list_xlsx_sheet_names,
        normalize_landclim_time_window_label,
        point_in_bbox,
        read_xlsx_sheet_rows,
        resolve_landclim_country,
    )

    pending = dict(features)
    pending_lineage: list[dict[str, object]] = []
    for sheet_name in list_xlsx_sheet_names(path):
        if not sheet_name.endswith(_LANDCLIM_I_MEAN_SUFFIX):
            continue
        rows = read_xlsx_sheet_rows(path, sheet_name)
        if len(rows) < 3:
            raise ValueError(f"LandClim I mean sheet {sheet_name} is missing data rows")
        mean_fields = validate_landclim_i_sheet(
            rows, source=path, sheet=sheet_name, uncertainty=False
        )
        header_index = _landclim_i_header_index(rows)
        time_window = normalize_landclim_time_window_label(
            sheet_name.removesuffix(_LANDCLIM_I_MEAN_SUFFIX)
        )
        standard_error_sheet = (
            sheet_name.removesuffix(_LANDCLIM_I_MEAN_SUFFIX)
            + _LANDCLIM_I_STANDARD_ERROR_SUFFIX
        )
        if lineage is not None:
            _require_native_row_numbers(path, sheet_name)
            _require_native_row_numbers(path, standard_error_sheet)
        try:
            error_rows = read_xlsx_sheet_rows(path, standard_error_sheet)
        except KeyError:
            error_rows = []
        if len(error_rows) < 3:
            raise ValueError(
                f"LandClim I standard-error sheet {standard_error_sheet} is missing or has no data rows"
            )
        error_fields = validate_landclim_i_sheet(
            error_rows, source=path, sheet=standard_error_sheet, uncertainty=True
        )
        if set(mean_fields) != set(error_fields):
            raise ValueError(
                f"LandClim I declared fields differ between sheets {sheet_name} and {standard_error_sheet}: "
                f"missing={sorted(set(mean_fields) - set(error_fields))}, "
                f"unexpected={sorted(set(error_fields) - set(mean_fields))}"
            )
        error_cells = read_error_cells(path, standard_error_sheet)
        standard_errors = {
            cell.physical_key: cell
            for cell in error_cells.values()
            if cell.physical_key is not None
        }
        headers = rows[header_index]
        for row_number, row in enumerate(rows[header_index + 1 :], header_index + 2):
            cell_label = clean_optional_text(row[2]) if len(row) > 2 else ""
            geometry = grid_geometry_from_nw_cell_label(cell_label)
            if geometry is None:
                continue
            physical_key = physical_cell_key(geometry, source_label=cell_label)
            center_longitude, center_latitude = _polygon_center(geometry)
            if not point_in_bbox(center_longitude, center_latitude, bbox):
                continue
            country = resolve_landclim_country(
                longitude=center_longitude,
                latitude=center_latitude,
                country_boundaries=country_boundaries,
                reported_country=row[0] if row else "",
            )
            if not country:
                continue
            estimates = _numeric_values(headers, row, start_index=4)
            if not estimates:
                continue
            cell_id = clean_optional_text(row[1])
            error_cell = standard_errors.get(physical_key)
            if error_cell is not None and error_cell.source_id != cell_id:
                raise ValueError(
                    f"LandClim I mean/standard-error source grid identity differs for {physical_key}"
                )
            error_values = error_cell.values if error_cell is not None else {}
            _require_uncertainty_pair(
                estimates,
                error_values,
                dataset_id="897303",
                record_id=f"{cell_id}:{time_window}:{value_group}",
            )
            merge_cell_group(
                pending,
                geometry=geometry,
                source_id=cell_id,
                label=cell_label,
                window=time_window,
                country=country,
                path=path,
                sheet_name=sheet_name,
                group=value_group,
                estimates=estimates,
                errors=error_values,
            )
            if lineage is not None:
                assert error_cell is not None
                pending_lineage.append(
                    {
                        "workbook": path.name,
                        "source_grid_id": cell_id,
                        "physical_cell": physical_key,
                        "source_cell_label": cell_label,
                        "window": time_window,
                        "group": value_group,
                        "mean": {"sheet": sheet_name, "row": row_number},
                        "standard_error": {
                            "sheet": standard_error_sheet,
                            "row": error_cell.row,
                        },
                        "variables": list(estimates),
                        "mean_columns": {
                            clean_optional_text(header): index + 1
                            for index, header in enumerate(headers)
                            if index >= 4 and clean_optional_text(header) in estimates
                        },
                        "standard_error_columns": {
                            key: error_cell.columns[key] for key in estimates
                        },
                    }
                )
    features.update(pending)
    if lineage is not None:
        lineage.extend(pending_lineage)


def _landclim_i_values_by_cell(
    path: Path, sheet_name: str
) -> dict[str, dict[str, float]]:
    return {
        label: cell.values for label, cell in read_error_cells(path, sheet_name).items()
    }


def _landclim_i_header_index(rows: list[list[str]]) -> int:
    """Locate the LandClim I column header across source and fixture variants."""
    from . import clean_optional_text

    for index, row in enumerate(rows[:3]):
        if len(row) > 2 and clean_optional_text(row[2]) in {"Cell", "Grid cell"}:
            numeric_headers = [
                value for item in row[4:] if (value := clean_optional_text(item))
            ]
            if len(numeric_headers) != len(set(numeric_headers)):
                raise ValueError("LandClim I workbook repeats numeric headers")
            return index
    raise ValueError("LandClim I time-window sheet is missing its cell header")
