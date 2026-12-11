"""Changing support must not masquerade as within-cell change."""

from fractions import Fraction

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.classification import TAXA
from bijux_pollenomics_dev.landscape_history.landclim.inputs import WINDOWS, CellWindow
from bijux_pollenomics_dev.landscape_history.landclim.support_decomposition import (
    decompose,
)


def cell(
    grid: str, latitude: float, window: tuple[int, int], first: float, second: float
) -> CellWindow:
    """Construct a closed synthetic pair of tree taxa on one source window."""
    values = dict.fromkeys(TAXA, 0.0)
    values["Pinus"] = first
    values["Betula"] = second
    values["AL"] = values["OL"] = 0.0
    return CellWindow(grid, 15.5, latitude, *window, "high", values, {}, "eligible", "")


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


def test_small_matched_change_survives_rounded_mean_cancellation() -> None:
    cells = tuple(
        cell(grid, 59.5, window, *(old if window == WINDOWS[1] else new))
        for grid, old, new in [
            ("a", (0.0, 100.0), (1.0, 99.0)),
            ("b", (1.0, 99.0), (0.0, 100.0)),
            ("c", (0.0, 100.0), (1e-20, 100.0)),
        ]
        for window in WINDOWS[:2]
    )
    metric = decompose(cells, WINDOWS[1], WINDOWS[0])[1]["metrics"]["conifers"]
    assert metric["older_mean"] == metric["younger_mean"]
    assert metric["difference_pp"] == float(Fraction(1e-20) / 3)
    assert metric["within_cell_pp"] == metric["difference_pp"]
    assert metric["older_support_pp"] == metric["newer_support_pp"] == 0.0


def test_unrepresentable_nonzero_mean_refuses() -> None:
    cells = tuple(
        cell(
            grid,
            59.5,
            window,
            5e-324 if grid == "a" and window == WINDOWS[0] else 0.0,
            100.0,
        )
        for grid in ("a", "b", "c", "d")
        for window in WINDOWS[:2]
    )
    with pytest.raises(
        ValueError, match="Support decomposition value is not representable"
    ):
        decompose(cells, WINDOWS[1], WINDOWS[0])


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
    native_components = {
        "conifers": ("Abies.alba", "Picea", "Pinus"),
        "broadleaved_trees": (
            "Alnus.glutinosa",
            "Betula",
            "Carpinus.betulus",
            "Carpinus.orientalis",
            "Castanea",
            "Fagus.sylvatica",
            "Fraxinus",
            "Quercus.deciduous",
            "Quercus.evergreen",
            "Tilia",
            "Ulmus",
        ),
        "shrubs_heath": (
            "Buxus.sempervirens",
            "Calluna.vulgaris",
            "Corylus.avellana",
            "Ericaceae",
            "Juniperus",
            "Phillyrea",
            "Pistacia",
            "Salix",
        ),
        "non_cereal_herbs": (
            "Amanranthaceae.Chenopodiaceae",
            "Artemisia",
            "Cyperaceae",
            "Filipendula",
            "Plantago.lanceolata.type",
            "Poaceae",
            "Rumex.acetosa.t",
        ),
        "cereals": ("Cerealia.t", "Secale"),
        "source_OL": ("OL",),
        "source_AL": ("AL",),
    }
    native_components["tree_assigned"] = (
        native_components["conifers"] + native_components["broadleaved_trees"]
    )
    native_components["other_non_tree"] = (
        native_components["shrubs_heath"] + native_components["non_cereal_herbs"]
    )
    native_components["non_tree"] = (
        native_components["other_non_tree"] + native_components["cereals"]
    )
    for i in range(len(WINDOWS) - 1):
        for row in decompose(cells, WINDOWS[i + 1], WINDOWS[i]):

            def raw_mean(
                ids: list[str], date: int, columns: tuple[str, ...]
            ) -> float | None:
                if not ids:
                    return None
                w = [
                    math.cos(math.radians(float(native[date][g]["latDD"]))) for g in ids
                ]
                return sum(
                    weight
                    * sum(float(native[date][grid][column]) for column in columns)
                    for grid, weight in zip(ids, w, strict=True)
                ) / sum(w)

            assert set(row["metrics"]) == set(native_components)
            for metric, columns in native_components.items():
                m = row["metrics"][metric]
                for key, pop, date in (
                    ("older_mean", "older", i + 1),
                    ("older_intersection_mean", "intersection", i + 1),
                    ("younger_intersection_mean", "intersection", i),
                    ("younger_mean", "younger", i),
                ):
                    expected = raw_mean(row[pop]["grid_ids"], date, columns)
                    assert (
                        m[key] == pytest.approx(expected, abs=1e-10)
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
    north = {
        window: {
            c.grid_id
            for c in cells
            if c.status == "eligible"
            and 64 <= c.latitude < 67
            and (c.younger_bp, c.older_bp) == window
        }
        for window in WINDOWS[:8]
    }
    pair = north[WINDOWS[1]] & north[WINDOWS[0]]
    assert pair == {"1235", "1336"}
    assert set.intersection(*north.values()) == set()
    assert (
        set(decompose(cells, WINDOWS[1], WINDOWS[0])[3]["intersection"]["grid_ids"])
        == pair
    )
    assert (
        summarize_turnover(cells, WINDOWS[1], WINDOWS[0])[3]["reason"]
        == "no_common_valid_cohort"
    )


def test_committed_table_matches_producer_and_detects_corruption() -> None:
    import os
    from pathlib import Path
    import subprocess
    import sys

    root = Path.cwd()
    table = root / "reports/science/swedish-landscape-history/support-decomposition.csv"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics_dev.landscape_history.landclim.support_decomposition",
            "--repository",
            str(root),
            "--csv",
        ],
        cwd=root,
        env=os.environ.copy(),
        check=True,
        capture_output=True,
    ).stdout
    committed = table.read_bytes()
    assert committed == result
    corrupted = committed.replace(b"100-350,0-100", b"100-351,0-100", 1)
    assert corrupted != committed
    with pytest.raises(AssertionError):
        assert corrupted == result
