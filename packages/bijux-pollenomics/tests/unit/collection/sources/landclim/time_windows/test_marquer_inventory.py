"""The source inventory retains records when one grid support is refused."""

from pathlib import Path
import os

import pytest

from bijux_pollenomics.collection.sources.landclim.time_windows.marquer_inventory import (
    inventory_marquer_workbook,
)
from bijux_pollenomics.collection.sources.landclim.time_windows import marquer
from bijux_pollenomics.collection.sources.landclim.time_windows import marquer_inventory

ROOT = Path(
    os.environ.get(
        "BIJUX_LANDCLIM_REPOSITORY", str(Path(__file__).resolve().parents[8])
    )
)
WORKBOOK = ROOT / "data/landclim/raw/marquer_2017_reveals_taxa_grid_cells.xlsx"


def test_retained_source_accounts_for_every_grid_and_pair() -> None:
    inventory = inventory_marquer_workbook(WORKBOOK)
    assert len(inventory["grids"]) == 36
    assert len(inventory["records"]) == 900
    assert len(inventory["windows"]) == 25
    assert inventory["windows"][0]["source_label"] == "0-100"
    assert inventory["value_unit"] == "proportion_of_grid_cell"
    assert sum(not row["means"] for row in inventory["records"]) == 40
    refused = [
        grid for grid in inventory["grids"] if grid["geometry_status"] == "refused"
    ]
    assert [grid["cell_id"] for grid in refused] == ["17"]
    assert refused[0]["metadata_rows"] == [84, 85]
    assert refused[0]["inferred_geometry"] is None
    assert len(refused[0]["source_coordinates"]) == 2
    assert (
        sum(grid["inferred_geometry"] is not None for grid in inventory["grids"]) == 35
    )
    assert all("country" not in grid for grid in inventory["grids"])
    ambiguous = [
        grid
        for grid in inventory["grids"]
        if grid["geometry_status"] == "inferred_with_coordinate_conflict"
    ]
    assert [grid["cell_id"] for grid in ambiguous] == ["7", "14", "19", "22"]
    first = ambiguous[0]["source_coordinates"][0]
    assert first["longitude"] == "-9.24.57E"
    assert first["locator"] == {"sheet": "Metadata", "row": 60}
    assert first["longitude_sign_hemisphere_conflict"] is True
    assert (
        sum(
            item["longitude_sign_hemisphere_conflict"]
            for grid in ambiguous
            for item in grid["source_coordinates"]
        )
        == 11
    )
    assert sum(row["cell_id"] == "17" for row in inventory["records"]) == 25


def test_changed_workbook_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "source.xlsx"
    path.write_bytes(WORKBOOK.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="workbook"):
        inventory_marquer_workbook(path)


def test_changed_owner_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "marquer.py"
    path.write_text("changed", encoding="utf-8")
    monkeypatch.setattr(marquer, "__file__", str(path))
    with pytest.raises(ValueError, match="owner"):
        inventory_marquer_workbook(WORKBOOK)


@pytest.mark.parametrize("mutation", ["missing", "extra", "duplicate"])
def test_changed_record_population_is_refused(
    mutation: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = marquer_inventory.read_xlsx_sheet_rows

    def altered(path: Path, sheet: str) -> list[list[str]]:
        rows = original(path, sheet)
        if sheet in {"REVEALS 36GCs", "SE_REVEALS 36GCs"}:
            rows = [row.copy() for row in rows]
            if mutation == "missing":
                rows.pop()
            elif mutation == "duplicate":
                rows.append(rows[1].copy())
            else:
                row = rows[1].copy()
                row[0] = "GC17-26"
                rows.append(row)
        return rows

    monkeypatch.setattr(marquer_inventory, "read_xlsx_sheet_rows", altered)
    with pytest.raises(ValueError):
        inventory_marquer_workbook(WORKBOOK)
