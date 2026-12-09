"""The Marquer source keeps unmatched grid support out of map geometry."""

import os
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import pytest

from bijux_pollenomics.collection.intake.workbooks import CapturedWorkbook
from bijux_pollenomics.collection.sources.landclim import time_windows
from bijux_pollenomics.collection.sources.landclim.review import (
    build_landclim_spatiotemporal_review,
)
from bijux_pollenomics.collection.sources.landclim.time_windows.marquer_inventory import (
    inventory_marquer_workbook,
)

ROOT = Path(
    os.environ.get(
        "BIJUX_LANDCLIM_REPOSITORY", str(Path(__file__).resolve().parents[8])
    )
)
WORKBOOK = ROOT / "data/landclim/raw/marquer_2017_reveals_taxa_grid_cells.xlsx"


def test_marquer_inventory_accepts_captured_bytes_after_path_changes(
    tmp_path: Path,
) -> None:
    """All sheets come from one already captured, authenticated payload."""
    path = tmp_path / WORKBOOK.name
    path.write_bytes(WORKBOOK.read_bytes())
    captured = CapturedWorkbook(path.name, path.read_bytes())
    path.write_bytes(b"changed after capture")
    inventory = inventory_marquer_workbook(captured, source_literals=True)
    assert len(inventory["records"]) == 900
    assert "source_literals" in inventory["records"][0]
    assert (
        next(grid for grid in inventory["grids"] if grid["cell_id"] == "17")[
            "inferred_geometry"
        ]
        is None
    )


def test_public_builder_retains_gc17_outside_spatial_features() -> None:
    """A refused geometry cannot discard the source's values or invent a polygon."""
    paths = {
        "marquer_2017_reveals_taxa_grid_cells.xlsx": WORKBOOK,
        "landclim_i_land_cover_types.xlsx": Path("unused-lct"),
        "landclim_i_plant_functional_types.xlsx": Path("unused-pft"),
        "landclim_ii_reveals_results.zip": Path("unused-ii"),
        "landclim_ii_grid_cell_quality.xlsx": Path("unused-quality"),
    }
    with (
        patch.object(
            time_windows, "capture_landclim_i_workbook", side_effect=lambda path: path
        ),
        patch.object(time_windows, "_merge_landclim_i_time_windows"),
        patch.object(time_windows, "_merge_landclim_ii_time_windows"),
        patch.object(time_windows, "landclim_ii_quality_lookup", return_value={}),
        patch.object(time_windows, "classify_country", return_value="SE"),
    ):
        result = time_windows.build_landclim_temporal_grid_geojson(
            paths, (-180, -90, 180, 90), {}
        )
    records = cast(list[dict[str, Any]], result["nonspatial_records"])
    assert len(records) == 25
    assert {row["cell_id"] for row in records} == {"GC17"}
    assert all(row["geometry"] is None for row in records)
    assert all(
        row["spatial_status"] == "unlocated_not_bbox_admitted" for row in records
    )
    assert all(row["bbox_filter_applied"] is False for row in records)
    assert all("country" not in row for row in records)
    assert all(row["value_unit"] == "proportion_of_grid_cell" for row in records)
    assert all(
        row["source_doi"] == "https://doi.org/10.1594/PANGAEA.900966" for row in records
    )
    assert all(row["license"] == "CC BY 4.0" for row in records)
    assert all(row["pollen_input_rights"] == "not_established" for row in records)
    assert sum(bool(row["means"]) for row in records) == 19
    assert sum(not row["means"] and not row["standard_errors"] for row in records) == 6
    assert all("787" not in str(row.get("geometry")) for row in records)
    features = cast(list[dict[str, Any]], result["features"])
    assert features
    assert all(
        feature["properties"]["parent_grid_record_id"] != "GC17" for feature in features
    )
    review = build_landclim_spatiotemporal_review([], result, {"datasets": []})
    assert review["nonspatial_record_count"] == 25


def test_source_changes_after_capture_do_not_change_inventory(
    tmp_path: Path, monkeypatch: Any
) -> None:
    """The inventory consumes the validated bytes even if the path is replaced."""
    from bijux_pollenomics.collection.sources.landclim.time_windows import (
        marquer_inventory,
    )

    path = tmp_path / WORKBOOK.name
    path.write_bytes(WORKBOOK.read_bytes())
    read = marquer_inventory.read_xlsx_sheet_rows
    calls = 0

    def replace_path_after_first_read(
        source: Path | CapturedWorkbook, sheet: str
    ) -> list[list[str]]:
        nonlocal calls
        calls += 1
        if calls == 1:
            path.write_bytes(b"replaced")
        return read(source, sheet)

    monkeypatch.setattr(
        marquer_inventory, "read_xlsx_sheet_rows", replace_path_after_first_read
    )
    inventory = inventory_marquer_workbook(path)
    assert len(inventory["records"]) == 900
    assert path.read_bytes() == b"replaced"


def test_gc17_candidate_compares_native_masks_and_errors() -> None:
    """A numeric candidate remains separate from physical identity and geometry."""
    from bijux_pollenomics.collection.sources.landclim.time_windows.marquer_candidate import (
        compare_gc17_candidate,
    )

    inventory = inventory_marquer_workbook(WORKBOOK)
    pft = ROOT / "data/landclim/raw/landclim_i_plant_functional_types.xlsx"
    capture = CapturedWorkbook(pft.name, pft.read_bytes())
    candidate = compare_gc17_candidate(inventory, capture)
    assert candidate is not None
    assert candidate["attribution"] == (
        "Gaillard, Marie-José (2019), PANGAEA, doi:10.1594/PANGAEA.897303"
    )
    assert candidate["candidate_grid_id"] == "787"
    assert candidate["status"] == "numeric_candidate_not_identity_or_geometry"
    windows = {row["source_record_id"]: row for row in candidate["windows"]}
    assert windows["GC17-3"]["status"] == "source_missing_target_present"
    for key in ("GC17-8", "GC17-14"):
        assert windows[key]["status"] == "unique_six_mean_match"
        assert len(windows[key]["matched_means"]) == 6
        assert (
            windows[key]["source_errors"]["Picea"]
            != windows[key]["target_errors"]["TBE1"]
        )
    assert windows["GC17-8"]["complete_candidate_count"] == 211
    assert windows["GC17-14"]["complete_candidate_count"] == 205
    changed = CapturedWorkbook(pft.name, capture.payload + b"changed")
    assert compare_gc17_candidate(inventory, changed) is None


def test_modified_retained_workbook_refuses_instead_of_legacy_fallback(
    tmp_path: Path,
) -> None:
    """A changed retained source cannot evade its source binding."""
    from bijux_pollenomics.collection.sources.landclim.time_windows.marquer_current import (
        capture_known_marquer,
    )

    path = tmp_path / WORKBOOK.name
    path.write_bytes(WORKBOOK.read_bytes() + b"valid zip trailer")
    with pytest.raises(ValueError, match="pinned source"):
        capture_known_marquer(path)
    custom = tmp_path / "custom.xlsx"
    custom.write_bytes(path.read_bytes())
    assert capture_known_marquer(custom) is None
