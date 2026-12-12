"""Independently reconstruct matched cell medians from retained edition rows."""

from fractions import Fraction
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
    WINDOWS,
    common_support,
    inspect,
    join,
)


def _median(values: list[Fraction]) -> Fraction | None:
    ordered = sorted(values)
    if not ordered:
        return None
    middle = len(ordered) // 2
    return (
        ordered[middle]
        if len(ordered) % 2
        else (ordered[middle - 1] + ordered[middle]) / 2
    )


def _cell(west: int, south: int) -> str:
    return f"{west:.6f},{south:.6f},{west + 1:.6f},{south + 1:.6f}"


COMPLETE = {
    _cell(west, south)
    for west, south in (
        (11, 58),
        (12, 57),
        (12, 63),
        (13, 55),
        (13, 56),
        (13, 58),
        (14, 56),
        (14, 57),
        (14, 60),
        (14, 63),
        (15, 56),
        (15, 60),
        (16, 56),
        (16, 57),
        (16, 61),
        (18, 68),
        (19, 64),
        (20, 68),
        (21, 67),
    )
}
EXCLUDED = {
    _cell(west, south)
    for west, south in (
        (12, 62),
        (13, 61),
        (14, 58),
        (14, 59),
        (16, 58),
        (19, 65),
        (20, 66),
        (20, 67),
    )
}


def _entry(value: float, unit: str) -> dict[str, Any]:
    return {"grid": "1", "mean": value, "se": 0.0, "unit": unit, "status": "eligible"}


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ([1.0], 1.0),
        ([1.0, 9.0], 5.0),
        ([1.0, 3.0, 9.0], 3.0),
        ([1.0, 3.0, 3.0, 9.0], 3.0),
    ],
)
def test_odd_even_tied_and_reordered_medians(
    values: list[float], expected: float
) -> None:
    first = {
        (str(i), window): _entry(0.0, "proportion_of_grid_cell")
        for i in range(len(values))
        for window in WINDOWS
    }
    second = {
        (str(i), window): _entry(value, "percentage_cover")
        for i, value in enumerate(values)
        for window in WINDOWS
    }
    rows = join(first, second)
    forward, reverse = common_support(rows), common_support(list(reversed(rows)))
    assert forward == reverse
    assert all(row["median_difference_pp"] == expected for row in forward["windows"])


def test_membership_change_removes_cell_from_every_common_window() -> None:
    first = {
        (cell, window): _entry(0.0, "proportion_of_grid_cell")
        for cell in ("a", "b")
        for window in WINDOWS
    }
    second = {
        (cell, window): _entry(value, "percentage_cover")
        for cell, value in (("a", 2.0), ("b", 10.0))
        for window in WINDOWS
    }
    assert common_support(join(first, second))["complete_cell_ids"] == ["a", "b"]
    del second[("b", WINDOWS[-1])]
    result = common_support(join(first, second))
    assert result["complete_cell_ids"] == ["a"]
    assert result["excluded_cells"][0]["physical_cell"] == "b"
    assert (
        result["excluded_cells"][0]["unavailable_windows"][0]["window"] == WINDOWS[-1]
    )
    assert all(item["median_difference_pp"] == 2.0 for item in result["windows"])


def test_source_cohorts_and_medians_match_independent_order_statistics() -> None:
    root = Path(
        os.environ.get(
            "BIJUX_LANDCLIM_REPOSITORY", str(Path(__file__).resolve().parents[5])
        )
    )
    report = inspect(root)  # Authenticates the reader's retained source inputs.
    rows = report["rows"]
    lookup = {(row["physical_cell"], row["window"]): row for row in rows}
    assert len(lookup) == len(rows) == 135
    universe = {cell for cell, _ in lookup}
    assert universe == COMPLETE | EXCLUDED and not COMPLETE & EXCLUDED
    per_window: dict[str, dict[str, Fraction]] = {}
    for window in WINDOWS:
        accepted = {}
        for cell in universe:
            row = lookup.get((cell, window))
            if row is None:
                continue
            first, second = row["landclim_i"], row["landclim_ii"]
            if (
                first is None
                or second is None
                or first["status"] != "eligible"
                or second["status"] != "eligible"
            ):
                assert row["status"] != "paired" and row["difference_pp"] is None
                continue
            assert (
                first["unit"] == "proportion_of_grid_cell"
                and second["unit"] == "percentage_cover"
            )
            difference = Fraction.from_float(
                float(second["mean"])
            ) - 100 * Fraction.from_float(float(first["mean"]))
            assert row["status"] == "paired"
            assert float(difference) == pytest.approx(
                row["difference_pp"], abs=1e-12, rel=0
            )
            accepted[cell] = difference
        per_window[window] = accepted
    intersection = set.intersection(*(set(rows) for rows in per_window.values()))
    assert intersection == COMPLETE
    assert len(set.union(*(set(rows) for rows in per_window.values()))) == 25
    assert report["common_support"]["complete_cell_ids"] == sorted(COMPLETE)
    assert {
        item["physical_cell"] for item in report["common_support"]["excluded_cells"]
    } == EXCLUDED
    for item in report["common_support"]["excluded_cells"]:
        cell = item["physical_cell"]
        expected = [window for window in WINDOWS if cell not in per_window[window]]
        assert [entry["window"] for entry in item["unavailable_windows"]] == expected
        for entry in item["unavailable_windows"]:
            row = lookup.get((cell, entry["window"]))
            assert entry["status"] == (
                row["status"] if row is not None else "missing_cell_window"
            )
            if row is not None:
                assert entry.get("unavailable_editions", []) == row.get(
                    "unavailable_editions", []
                )
    assert report["common_support"]["paired_rows"] == 95
    reported_all = [5.554, 5.815, 5.049, 2.789, 2.322]
    reported_common = [5.322, 6.407, 5.797, 2.804, 2.322]
    for index, window in enumerate(WINDOWS):
        all_median = _median(list(per_window[window].values()))
        common_median = _median([per_window[window][cell] for cell in COMPLETE])
        assert all_median is not None and common_median is not None
        assert float(all_median) == pytest.approx(
            report["windows"][index]["median_difference_pp"], abs=1e-12, rel=0
        )
        assert float(common_median) == pytest.approx(
            report["common_support"]["windows"][index]["median_difference_pp"],
            abs=1e-12,
            rel=0,
        )
        assert float(all_median) == pytest.approx(
            reported_all[index], abs=0.0005, rel=0
        )
        assert float(common_median) == pytest.approx(
            reported_common[index], abs=0.0005, rel=0
        )
