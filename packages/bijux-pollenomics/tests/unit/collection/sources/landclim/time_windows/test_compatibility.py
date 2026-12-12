"""Import and signature compatibility for LandClim time-window functions.

Since the original legacy snapshot, Marquer coordinate admission gained the
optional `refused` map and LandClim I merging gained optional `lineage` output.
Both are keyword-only and callers may still omit them.
"""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.landclim import time_windows

_LEGACY_FUNCTION_ORDER = [
    "build_landclim_temporal_grid_geojson",
    "_merge_marquer_time_windows",
    "_marquer_cell_geometries",
    "_marquer_grid_floor",
    "_merge_landclim_i_time_windows",
    "_merge_landclim_ii_time_windows",
    "_temporal_grid_feature",
    "_landclim_i_values_by_cell",
    "_bibliography_reference_keys",
    "_landclim_i_header_index",
    "_landclim_ii_standard_errors",
    "_numeric_values",
    "_numeric_mapping",
    "_require_uncertainty_pair",
    "_polygon_center",
    "_properties",
    "_grouped_values",
]


# The private compatibility surface includes opt-in refusal and lineage outputs.
_EXPECTED_SIGNATURES = {
    "build_landclim_temporal_grid_geojson": "(raw_paths: 'dict[str, Path]', bbox: 'tuple[float, "
    "float, float, float]', country_boundaries: 'Mapping[str, "
    "Mapping[str, object]]') -> 'dict[str, object]'",
    "_merge_marquer_time_windows": "(features: 'dict[tuple[str, str, str], dict[str, object]]', path: "
    "'Path', *, bbox: 'tuple[float, float, float, float]', "
    "country_boundaries: 'Mapping[str, Mapping[str, object]]') -> "
    "'None'",
    "_marquer_cell_geometries": "(path: 'Path', *, refused: 'dict[str, str] | None' = None) -> "
    "'dict[str, dict[str, object]]'",
    "_marquer_grid_floor": "(value: 'float') -> 'int'",
    "_merge_landclim_i_time_windows": "(features: 'dict[tuple[str, str, str], dict[str, object]]', "
    "path: 'Path', *, value_group: 'str', bbox: 'tuple[float, "
    "float, float, float]', country_boundaries: 'Mapping[str, "
    "Mapping[str, object]]', lineage: 'list[dict[str, object]] | "
    "None' = None) -> 'None'",
    "_merge_landclim_ii_time_windows": "(features: 'dict[tuple[str, str, str], dict[str, object]]', "
    "path: 'Path', *, quality_by_grid: 'dict[str, dict[str, "
    "str]]', bbox: 'tuple[float, float, float, float]', "
    "country_boundaries: 'Mapping[str, Mapping[str, object]]') -> "
    "'None'",
    "_temporal_grid_feature": "(*, dataset_id: 'str', cell_id: 'str', cell_label: 'str', time_window: "
    "'str', country: 'str', geometry: 'dict[str, object]', provenance_path: "
    "'str', provenance_locator: 'str', value_unit: 'str') -> 'dict[str, "
    "object]'",
    "_landclim_i_values_by_cell": "(path: 'Path', sheet_name: 'str') -> 'dict[str, dict[str, float]]'",
    "_bibliography_reference_keys": "(dataset_id: 'str') -> 'list[str]'",
    "_landclim_i_header_index": "(rows: 'list[list[str]]') -> 'int'",
    "_landclim_ii_standard_errors": "(archive: 'ZipFile') -> 'dict[tuple[str, str], dict[str, "
    "float]]'",
    "_numeric_values": "(headers: 'list[str]', row: 'list[str]', *, start_index: 'int') -> 'dict[str, "
    "float]'",
    "_numeric_mapping": "(row: 'Mapping[str, object]', *, excluded: 'set[str]') -> 'dict[str, float]'",
    "_require_uncertainty_pair": "(estimates: 'Mapping[str, float]', standard_errors: 'Mapping[str, "
    "float]', *, dataset_id: 'str', record_id: 'str') -> 'None'",
    "_polygon_center": "(geometry: 'Mapping[str, object]') -> 'tuple[float, float]'",
    "_properties": "(feature: 'dict[str, object]') -> 'dict[str, object]'",
    "_grouped_values": "(properties: 'dict[str, object]', key: 'str') -> 'dict[str, dict[str, "
    "float]]'",
}


def test_public_export_order_and_constant_are_unchanged() -> None:
    assert time_windows.__all__ == [
        "LANDCLIM_TEMPORAL_GRID_LAYER_KEY",
        "build_landclim_temporal_grid_geojson",
    ]
    assert time_windows.LANDCLIM_TEMPORAL_GRID_LAYER_KEY == (
        "landclim-reveals-temporal-grid"
    )


def test_signature_contract_covers_the_legacy_surface_in_order() -> None:
    assert list(_EXPECTED_SIGNATURES) == _LEGACY_FUNCTION_ORDER
    assert len(_EXPECTED_SIGNATURES) == 17


@pytest.mark.parametrize(("name", "expected"), _EXPECTED_SIGNATURES.items())
def test_legacy_callable_signature(name: str, expected: str) -> None:
    assert str(inspect.signature(getattr(time_windows, name))) == expected


def test_legacy_call_shapes_still_bind_without_opt_in_outputs() -> None:
    # The refusal map and source lineage are optional keyword-only additions.
    marquer = inspect.signature(time_windows._marquer_cell_geometries)
    marquer_bound = marquer.bind(Path("source.xlsx"))
    marquer_bound.apply_defaults()
    assert marquer_bound.arguments["refused"] is None

    first_edition = inspect.signature(time_windows._merge_landclim_i_time_windows)
    merge_bound = first_edition.bind(
        {},
        Path("source.xlsx"),
        value_group="land_cover_types",
        bbox=(5.0, 49.0, 8.0, 55.0),
        country_boundaries={},
    )
    merge_bound.apply_defaults()
    assert merge_bound.arguments["lineage"] is None


def test_legacy_call_shapes_execute_without_optional_collectors(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(time_windows, "read_xlsx_sheet_rows", lambda path, sheet: [])
    assert time_windows._marquer_cell_geometries(tmp_path / "source.xlsx") == {}
    monkeypatch.setattr(time_windows, "list_xlsx_sheet_names", lambda path: [])
    features: dict[tuple[str, str, str], dict[str, object]] = {}
    time_windows._merge_landclim_i_time_windows(
        features,
        tmp_path / "source.xlsx",
        value_group="land_cover_types",
        bbox=(5.0, 49.0, 8.0, 55.0),
        country_boundaries={},
    )
    assert features == {}


def test_legacy_dependency_and_private_imports_remain_reachable() -> None:
    for name in (
        "LANDCLIM_DATASET_METADATA",
        "Mapping",
        "Path",
        "TextIOWrapper",
        "ZipFile",
        "build_temporal_semantics",
        "classify_country",
        "clean_optional_text",
        "csv",
        "landclim_ii_quality_lookup",
        "list_xlsx_sheet_names",
        "math",
        "parse_bp_window_label",
        "parse_float",
        "point_in_bbox",
        "read_xlsx_sheet_rows",
        "re",
        "resolve_landclim_country",
        "time_window_sort_key",
    ):
        assert hasattr(time_windows, name)
