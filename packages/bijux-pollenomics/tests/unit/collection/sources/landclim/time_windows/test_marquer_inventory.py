"""The source inventory retains records when one grid support is refused."""

from collections.abc import Callable
import os
from pathlib import Path

import pytest

from bijux_pollenomics.collection.intake.workbooks import read_xlsx_sheet_rows
from bijux_pollenomics.collection.sources.landclim.time_windows import (
    marquer,
    marquer_inventory,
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


def test_retained_metadata_coordinate_groups_are_not_a_cell_crosswalk() -> None:
    rows = read_xlsx_sheet_rows(WORKBOOK, "Metadata")
    assert rows[83][:5] == [
        "GC-17",
        "Nida-27",
        "Balakauskas",
        "55.17.39N",
        "20.59.53E",
    ]
    assert rows[84][:5] == [
        "",
        "Juodkranté-29",
        "Balakauskas",
        "55.33.35N",
        "21.07.26E",
    ]
    assert rows[141][:2] == ["GC-33", "Badsjön"]
    assert [row[0] for row in rows[142:145]] == ["", "", ""]

    inventory = inventory_marquer_workbook(WORKBOOK)
    grids = inventory["grids"]
    multi = [grid for grid in grids if len(grid["metadata_rows"]) > 1]
    assert len(grids) == 36
    assert len(multi) == 28
    assert all(
        len(
            {
                (item["latitude"], item["longitude"])
                for item in grid["source_coordinates"]
            }
        )
        > 1
        for grid in multi
    )
    gc17 = next(grid for grid in grids if grid["cell_id"] == "17")
    assert gc17["metadata_rows"] == [84, 85]
    assert gc17["geometry_status"] == "refused"
    assert gc17["inferred_geometry"] is None
    gc33 = next(grid for grid in grids if grid["cell_id"] == "33")
    assert gc33["metadata_rows"] == [142, 143, 144, 145]
    assert (
        len(
            {
                (item["latitude"], item["longitude"])
                for item in gc33["source_coordinates"]
            }
        )
        == 3
    )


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


def test_source_literals_preserve_exact_workbook_cells_without_changing_defaults() -> (
    None
):
    baseline = inventory_marquer_workbook(WORKBOOK)
    selected = inventory_marquer_workbook(WORKBOOK, source_literals=True)
    assert len(selected["records"]) == 900
    for original, with_literals in zip(
        baseline["records"], selected["records"], strict=True
    ):
        assert {
            k: v for k, v in with_literals.items() if k != "source_literals"
        } == original
    assert {k: v for k, v in selected.items() if k != "records"} == {
        k: v for k, v in baseline.items() if k != "records"
    }
    rows = {r["record_id"]: r for r in selected["records"]}
    token = rows["GC33-14"]["source_literals"]["means"]["Pinus"]
    assert token == {"value": "0.44800099999999998", "column": 17}
    assert rows["GC33-14"]["mean_locator"] == {"sheet": "REVEALS 36GCs", "row": 815}
    assert rows["GC33-8"]["source_literals"]["standard_errors"]["Pinus"] == {
        "value": "9.6774799999999994E-2",
        "column": 17,
    }
    empty = [r for r in selected["records"] if not r["means"]]
    assert len(empty) == 40
    assert all(not r["source_literals"]["means"] for r in empty)


@pytest.mark.parametrize("replacement", ["", "No data", "0.5"])
def test_source_literals_refuse_missing_nonnumeric_or_changed_cell(
    replacement: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    original: Callable[[bytes, str], list[list[str]]] = marquer_inventory.__dict__[
        "_read_xlsx_sheet_rows_bytes"
    ]

    def altered(payload: bytes, sheet: str) -> list[list[str]]:
        rows = original(payload, sheet)
        if sheet == "REVEALS 36GCs":
            rows[814][16] = replacement
        return rows

    monkeypatch.setattr(marquer_inventory, "_read_xlsx_sheet_rows_bytes", altered)
    with pytest.raises(ValueError):
        inventory_marquer_workbook(WORKBOOK, source_literals=True)
