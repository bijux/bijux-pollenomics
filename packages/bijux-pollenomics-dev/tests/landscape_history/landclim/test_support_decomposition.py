"""Changing support must not masquerade as within-cell change."""

import pytest
from test_turnover import cell

from bijux_pollenomics_dev.landscape_history.landclim.inputs import WINDOWS
from bijux_pollenomics_dev.landscape_history.landclim.support_decomposition import (
    decompose,
)


def test_stationary_cells_turning_membership_and_empty_intersection() -> None:
    older, younger = WINDOWS[1], WINDOWS[0]
    cells = (
        cell("leaves", 59.5, older, 100, 0),
        cell("bridge", 59.5, older, 50, 50),
        cell("bridge", 59.5, younger, 50, 50),
        cell("arrives", 59.5, younger, 0, 100),
        cell("old-only", 65.5, older, 100, 0),
        cell("new-only", 65.5, younger, 0, 100),
    )
    result = decompose(cells, older, younger)
    row = result[1]
    metrics = row["metrics"]["conifers"]
    assert metrics["older_support_pp"] == pytest.approx(-25)
    assert metrics["within_cell_pp"] == 0
    assert metrics["newer_support_pp"] == pytest.approx(-25)
    assert metrics["difference_pp"] == pytest.approx(-50)
    assert row["older"]["grid_ids"] == ["bridge", "leaves"]
    assert row["intersection"]["grid_ids"] == ["bridge"]
    assert row["younger"]["grid_ids"] == ["arrives", "bridge"]
    empty = result[3]
    assert empty["reason"] == "empty_intersection"
    assert empty["metrics"]["conifers"]["difference_pp"] == pytest.approx(-100)
    assert empty["metrics"]["conifers"]["within_cell_pp"] is None


def test_every_transition_matches_raw_archive_and_closes() -> None:
    import csv
    import io
    import math
    from pathlib import Path
    from zipfile import ZipFile

    from bijux_pollenomics_dev.landscape_history.landclim.inputs import load_cells
    from bijux_pollenomics_dev.landscape_history.landclim.turnover import (
        summarize_turnover,
    )

    cells = load_cells(Path.cwd())
    archive = Path("data/landclim/raw/landclim_ii_reveals_results.zip")
    with ZipFile(archive) as source:
        native = []
        for number in range(1, len(WINDOWS) + 1):
            name = f"LANDCLIMII.RV.means.JUN2021/TW{number}.RV.estimates.jun21.csv"
            with source.open(name) as stream:
                native.append(
                    {
                        row["LCGRID_ID"]: row
                        for row in csv.DictReader(
                            io.TextIOWrapper(stream, encoding="utf-8-sig")
                        )
                    }
                )
    for i in range(len(WINDOWS) - 1):
        for row in decompose(cells, WINDOWS[i + 1], WINDOWS[i]):

            def raw_mean(ids: list[str], date: int) -> float | None:
                if not ids:
                    return None
                w = [
                    math.cos(math.radians(float(native[date][g]["latDD"]))) for g in ids
                ]
                return sum(
                    weight * float(native[date][grid]["OL"])
                    for grid, weight in zip(ids, w, strict=True)
                ) / sum(w)

            m = row["metrics"]["source_OL"]
            for key, pop, date in (
                ("older_mean", "older", i + 1),
                ("older_intersection_mean", "intersection", i + 1),
                ("younger_intersection_mean", "intersection", i),
                ("younger_mean", "younger", i),
            ):
                expected = raw_mean(row[pop]["grid_ids"], date)
                assert (
                    m[key] == pytest.approx(expected)
                    if expected is not None
                    else m[key] is None
                )
            for pop in ("older", "intersection", "younger"):
                p = row[pop]
                assert p["count"] == len(p["grid_ids"])
                if p["count"]:
                    assert sum(p["weights"].values()) == pytest.approx(1)
            for values in row["metrics"].values():
                if row["intersection"]["count"]:
                    assert sum(
                        values[k]
                        for k in (
                            "older_support_pp",
                            "within_cell_pp",
                            "newer_support_pp",
                        )
                    ) == pytest.approx(values["difference_pp"], abs=1e-11)
                else:
                    assert values["within_cell_pp"] is None
    assert (
        summarize_turnover(cells, WINDOWS[1], WINDOWS[0])[3]["reason"]
        == "no_common_valid_cohort"
    )
