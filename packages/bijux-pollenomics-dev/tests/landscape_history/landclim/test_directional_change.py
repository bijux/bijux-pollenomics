"""Directional modeled-cover changes on matched source cells."""

import csv
from fractions import Fraction
import io
import math
from pathlib import Path
from zipfile import ZipFile

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.classification import GROUPS, TAXA
from bijux_pollenomics_dev.landscape_history.landclim.directional_change import (
    summarize_directions,
)
from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
    WINDOWS,
    CellWindow,
    load_cells,
)
from bijux_pollenomics_dev.landscape_history.landclim.turnover import summarize_turnover


def cell(
    grid: str, latitude: float, window: tuple[int, int], first: float, second: float
) -> CellWindow:
    values = dict.fromkeys(TAXA, 0.0)
    values["Pinus"], values["Betula"] = first, second
    values["AL"] = values["OL"] = 0.0
    return CellWindow(
        grid, 15.5, latitude, window[0], window[1], "high", values, {}, "eligible", ""
    )


def test_equal_opposite_changes_are_visible_and_reverse() -> None:
    cells = tuple(
        cell(grid, 59.5, window, *(old if window != WINDOWS[0] else new))
        for grid, old, new in [("a", (100, 0), (0, 100)), ("b", (0, 100), (100, 0))]
        for window in WINDOWS[:8]
    )
    forward = summarize_directions(cells, WINDOWS[1], WINDOWS[0])[1]["groups"]
    reverse = summarize_directions(cells, WINDOWS[0], WINDOWS[1])[1]["groups"]
    for group in ("conifers", "broadleaved_trees"):
        assert forward[group]["positive_pp"] == pytest.approx(50)
        assert forward[group]["negative_pp"] == pytest.approx(50)
        assert forward[group]["signed_pp"] == pytest.approx(0)
        assert forward[group]["positive_pp"] == reverse[group]["negative_pp"]


def test_directional_prevalence_is_distinct_from_change_magnitude() -> None:
    cells = tuple(
        cell(grid, 59.5, window, *(old if window != WINDOWS[0] else new))
        for grid, old, new in [
            ("a", (50, 50), (51, 49)),
            ("b", (50, 50), (46, 54)),
            ("c", (50, 50), (50, 50)),
        ]
        for window in WINDOWS[:8]
    )
    forward = summarize_directions(cells, WINDOWS[1], WINDOWS[0])[1]["groups"][
        "conifers"
    ]
    reverse = summarize_directions(cells, WINDOWS[0], WINDOWS[1])[1]["groups"][
        "conifers"
    ]
    prevalence = forward["area_prevalence"]
    assert prevalence["increase"]["grid_ids"] == ["a"]
    assert prevalence["decrease"]["grid_ids"] == ["b"]
    assert prevalence["unchanged"]["grid_ids"] == ["c"]
    assert all(
        Fraction(prevalence[key]["fraction_exact"]) == Fraction(1, 3)
        for key in ("increase", "decrease", "unchanged")
    )
    assert forward["positive_pp"] == pytest.approx(1 / 3)
    assert forward["negative_pp"] == pytest.approx(4 / 3)
    assert reverse["area_prevalence"]["increase"] == prevalence["decrease"]
    assert reverse["area_prevalence"]["decrease"] == prevalence["increase"]
    assert reverse["area_prevalence"]["unchanged"] == prevalence["unchanged"]


def test_directional_prevalence_uses_area_not_cell_count() -> None:
    from bijux_pollenomics_dev.landscape_history.landclim.aggregation import (
        cell_area_km2,
    )

    cells = tuple(
        cell(grid, lat, window, *(old if window != WINDOWS[0] else new))
        for grid, lat, old, new in [
            ("a", 58.5, (50, 50), (51, 49)),
            ("b", 60.5, (50, 50), (49, 51)),
        ]
        for window in WINDOWS[:8]
    )
    area = summarize_directions(cells, WINDOWS[1], WINDOWS[0])[1]["groups"]["conifers"][
        "area_prevalence"
    ]
    a, b = Fraction(cell_area_km2(58.5)), Fraction(cell_area_km2(60.5))
    assert Fraction(area["increase"]["fraction_exact"]) == a / (a + b)
    assert Fraction(area["decrease"]["fraction_exact"]) == b / (a + b)
    assert area["increase"]["fraction"] != 0.5
    assert Fraction(area["unchanged"]["fraction_exact"]) == 0


@pytest.mark.parametrize("bad", [0.0, -1.0, float("nan"), float("inf")])
def test_directional_prevalence_refuses_invalid_area_weights(
    monkeypatch: pytest.MonkeyPatch, bad: float
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim import directional_change

    cells = tuple(cell("a", 59.5, window, 50, 50) for window in WINDOWS[:8])
    monkeypatch.setattr(directional_change, "cell_area_km2", lambda _: bad)
    with pytest.raises(ValueError, match="finite and positive"):
        summarize_directions(cells, WINDOWS[1], WINDOWS[0])


def test_signed_residual_survives_rounded_directional_cancellation() -> None:
    cells = tuple(
        cell(grid, 59.5, window, *(old if window != WINDOWS[0] else new))
        for grid, old, new in [
            ("a", (0.0, 100.0), (1.0, 99.0)),
            ("b", (1.0, 99.0), (0.0, 100.0)),
            ("c", (0.0, 100.0), (1e-20, 100.0)),
        ]
        for window in WINDOWS[:8]
    )
    forward = summarize_directions(cells, WINDOWS[1], WINDOWS[0])[1]["groups"][
        "conifers"
    ]
    reverse = summarize_directions(cells, WINDOWS[0], WINDOWS[1])[1]["groups"][
        "conifers"
    ]
    assert forward["positive_pp"] == forward["negative_pp"]
    assert forward["signed_pp"] == float(Fraction(1e-20) / 3)
    assert reverse["signed_pp"] == -forward["signed_pp"]


def test_unrepresentable_nonzero_direction_refuses() -> None:
    cells = tuple(
        cell(grid, 59.5, window, *(old if window != WINDOWS[0] else new))
        for grid, old, new in [
            ("a", (0.0, 100.0), (5e-324, 100.0)),
            ("b", (5e-324, 100.0), (0.0, 100.0)),
            ("c", (0.0, 100.0), (0.0, 100.0)),
            ("d", (0.0, 100.0), (0.0, 100.0)),
        ]
        for window in WINDOWS[:8]
    )
    with pytest.raises(ValueError, match="Directional change is not representable"):
        summarize_directions(cells, WINDOWS[1], WINDOWS[0])


def test_seven_transitions_match_raw_source_and_turnover() -> None:
    root = Path.cwd()
    cells = load_cells(root)
    with ZipFile(root / "data/landclim/raw/landclim_ii_reveals_results.zip") as archive:
        tables = []
        for window in range(1, 9):
            name = f"LANDCLIMII.RV.means.JUN2021/TW{window}.RV.estimates.jun21.csv"
            with archive.open(name) as stream:
                tables.append(
                    {
                        row["LCGRID_ID"]: row
                        for row in csv.DictReader(
                            io.TextIOWrapper(stream, encoding="utf-8-sig")
                        )
                    }
                )
    for younger in range(7):
        first, second = WINDOWS[younger + 1], WINDOWS[younger]
        rows = summarize_directions(cells, first, second)
        baseline = summarize_turnover(cells, first, second)
        for row, previous in zip(rows, baseline, strict=True):
            assert row["grid_ids"] == previous["grid_ids"]
            assert row["selected_area_km2"] == previous["selected_area_km2"]
            if not row["count"]:
                assert row["groups"] is None
                continue
            ids = row["grid_ids"]
            weights = [
                math.cos(math.radians(float(tables[younger][g]["latDD"]))) for g in ids
            ]
            for name, taxa in GROUPS.items():
                changes = [
                    sum(
                        float(tables[younger][g][t]) - float(tables[younger + 1][g][t])
                        for t in taxa
                    )
                    for g in ids
                ]
                positive = sum(
                    w * max(d, 0) for w, d in zip(weights, changes, strict=True)
                ) / sum(weights)
                negative = sum(
                    w * max(-d, 0) for w, d in zip(weights, changes, strict=True)
                ) / sum(weights)
                result = row["groups"][name]
                before = [
                    math.fsum(float(tables[younger + 1][g][t]) for t in taxa)
                    for g in ids
                ]
                after = [
                    math.fsum(float(tables[younger][g][t]) for t in taxa) for g in ids
                ]
                exact_changes = [
                    Fraction(a) - Fraction(b)
                    for a, b in zip(after, before, strict=True)
                ]
                fractions = []
                directions = [
                    "increase" if d > 0 else "decrease" if d < 0 else "unchanged"
                    for d in exact_changes
                ]
                for label in ("increase", "decrease", "unchanged"):
                    actual = result["area_prevalence"][label]
                    assert actual["grid_ids"] == [
                        g
                        for g, direction in zip(ids, directions, strict=True)
                        if direction == label
                    ]
                    expected = math.fsum(
                        w
                        for w, direction in zip(weights, directions, strict=True)
                        if direction == label
                    ) / math.fsum(weights)
                    assert actual["fraction"] == pytest.approx(expected, abs=1e-14)
                    fractions.append(Fraction(actual["fraction_exact"]))
                assert sum(fractions) == 1
                assert result["positive_pp"] == pytest.approx(positive, abs=1e-10)
                assert result["negative_pp"] == pytest.approx(negative, abs=1e-10)
                assert result["signed_pp"] == pytest.approx(
                    sum(w * d for w, d in zip(weights, changes, strict=True))
                    / sum(weights),
                    abs=1e-10,
                )
            gap = sum(
                min(x["positive_pp"], x["negative_pp"]) for x in row["groups"].values()
            )
            assert gap == pytest.approx(previous["cancellation_pp"], abs=1e-10)


def test_directional_runtime_must_match_requested_repository(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim import directional_change

    monkeypatch.setattr(
        directional_change, "__file__", str(Path.cwd() / "CHANGELOG.md")
    )
    with pytest.raises(
        ValueError, match="runtime source differs.*directional_change.py"
    ):
        directional_change.directional_calculation_pins(Path.cwd())


def assert_table_matches_directions(report: str) -> None:
    """Match every labeled table position to its fixed-cohort calculation."""
    section = report.split("## Opposing changes within latitude bands\n", 1)[1]
    section = section.split("\n## ", 1)[0]
    lines = [line for line in section.splitlines() if line.startswith("| ")]
    assert len(lines) == 27
    parsed = [[part.strip() for part in line.strip("|").split("|")] for line in lines]
    headers = ["Band", "Group"]
    for i in range(7):
        old, young = WINDOWS[i + 1], WINDOWS[i]
        headers.append(f"{old[0]}–{old[1]} → {young[0]}–{young[1]} BP")
    assert parsed[0] == headers
    assert parsed[1] == ["---"] * 9
    cells = load_cells(Path.cwd())
    transitions = [
        summarize_directions(cells, WINDOWS[i + 1], WINDOWS[i]) for i in range(7)
    ]
    for band in range(5):
        for index, group in enumerate(GROUPS):
            row = parsed[2 + band * 5 + index]
            assert row[:2] == [
                f"{55 + 3 * band}–{58 + 3 * band}°N",
                group.replace("_", " "),
            ]
            expected = []
            for transition in transitions:
                groups = transition[band]["groups"]
                if groups is None:
                    expected.append("—")
                else:
                    value = groups[group]
                    expected.append(
                        f"+{value['positive_pp']:.3f} / −{value['negative_pp']:.3f}"
                    )
            assert row[2:] == expected


def test_report_table_matches_all_directional_results() -> None:
    report = (
        Path.cwd() / "reports/science/swedish-landscape-history/methods.md"
    ).read_text()
    assert_table_matches_directions(report)
    later = report.replace(
        "| 61–64°N | 1082, 1128, 1178, 1180 |", "| altered later table |", 1
    )
    assert later != report
    assert_table_matches_directions(later)
    corrupted = report.replace("+8.650 / −0.149", "+8.651 / −0.149", 1)
    assert corrupted != report
    with pytest.raises(AssertionError):
        assert_table_matches_directions(corrupted)
