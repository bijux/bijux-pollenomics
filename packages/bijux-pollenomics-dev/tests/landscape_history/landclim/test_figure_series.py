"""Protect scientific ranges and missing support at the plotting boundary."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import runpy
import sys
from typing import Any

import pytest


@pytest.fixture
def series() -> dict[str, Any]:
    repository = Path(__file__).resolve().parents[5]
    return runpy.run_path(
        str(repository / "reports/science/swedish-landscape-history/figure_series.py")
    )


def row(
    younger: int,
    older: int,
    mean: float | None,
    low: float | None,
    high: float | None,
    count: int = 2,
) -> dict[str, Any]:
    return {
        "younger_bp": younger,
        "older_bp": older,
        "count": count,
        "metrics": {"cereals": {"mean": mean, "minimum": low, "maximum": high}},
    }


def test_midpoints_keep_saved_means_and_full_extrema(series: dict[str, Any]) -> None:
    x, mean, low, high = series["envelope"](
        [row(0, 100, 3.0, 0.0, 12.0), row(100, 350, 6.0, 1.0, 22.0)], "cereals"
    )
    assert x == [50.0, 225.0]
    assert mean == [3.0, 6.0]
    assert low == [0.0, 1.0]
    assert high == [12.0, 22.0]


def test_missing_window_does_not_become_zero_or_bridge(series: dict[str, Any]) -> None:
    x, mean, low, high = series["envelope"](
        [
            row(0, 100, 3.0, 0.0, 12.0),
            row(100, 350, None, None, None, 0),
            row(350, 700, 6.0, 1.0, 22.0),
        ],
        "cereals",
    )
    assert x == [50.0, 225.0, 525.0]
    assert all(math.isnan(values[1]) for values in (mean, low, high))
    assert mean[0] == 3.0 and mean[2] == 6.0


def test_absent_source_interval_inserts_a_break(series: dict[str, Any]) -> None:
    x, mean, low, high = series["envelope"](
        [row(0, 100, 3.0, 0.0, 12.0), row(350, 700, 6.0, 1.0, 22.0)], "cereals"
    )
    assert x[0] == 50.0 and x[2] == 525.0
    assert all(math.isnan(values[1]) for values in (x, mean, low, high))


def test_zero_and_single_grid_ranges_stay_degenerate(series: dict[str, Any]) -> None:
    _, mean, low, high = series["envelope"](
        [row(0, 100, 0.0, 0.0, 0.0, 1), row(100, 350, 12.0, 12.0, 12.0, 1)], "cereals"
    )
    assert mean == low == high == [0.0, 12.0]


@pytest.mark.parametrize("count", [-1, True, 1.5, "1"])
def test_invalid_grid_counts_refuse_plotting(
    series: dict[str, Any], count: Any
) -> None:
    with pytest.raises(ValueError, match="count"):
        series["envelope"]([row(0, 100, 5.0, 0.0, 10.0, count)], "cereals")


def test_single_grid_cannot_have_nonzero_spatial_range(series: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="single"):
        series["envelope"]([row(0, 100, 5.0, 0.0, 10.0, 1)], "cereals")


def test_single_grid_allows_rounding_at_source_precision(
    series: dict[str, Any],
) -> None:
    _, mean, low, high = series["envelope"](
        [row(0, 100, 23.850240182636153, 23.85024018263615, 23.85024018263615, 1)],
        "cereals",
    )
    assert mean == [23.850240182636153]
    assert low == high == [23.85024018263615]


@pytest.mark.parametrize("count", [-1, 1])
def test_paired_figure_refuses_invalid_support_before_export(
    monkeypatch: pytest.MonkeyPatch, count: int
) -> None:
    plt = pytest.importorskip("matplotlib.pyplot")

    repository = Path(__file__).resolve().parents[5]
    report = repository / "reports/science/swedish-landscape-history"
    monkeypatch.syspath_prepend(str(report))
    renderer = runpy.run_path(str(report / "render.py"))
    sample = row(0, 100, 5.0, 0.0, 10.0, count)
    sample["metrics"]["source_OL"] = {"mean": 50.0, "minimum": 50.0, "maximum": 50.0}
    sample["south_latitude"] = 55.0
    sample["north_latitude"] = 58.0
    figure, axis = plt.subplots()
    try:
        with pytest.raises(ValueError):
            renderer["paired_panel"](axis, [sample], 25.0, recent=True)
    finally:
        plt.close(figure)


def _render_row(*, count: int = 2, band: int = 0) -> dict[str, Any]:
    value = {"mean": 5.0, "minimum": 0.0, "maximum": 10.0}
    metrics = {
        name: dict(value)
        for name in (
            "source_OL",
            "cereals",
            "tree_assigned",
            "non_tree",
            "rye",
            "other_cereals",
            "plantain",
            "non_cereal_herbs",
        )
    }
    metrics["plantain"] = {"mean": 0.5, "minimum": 0.0, "maximum": 1.0}
    return {
        "younger_bp": 0,
        "older_bp": 100,
        "count": count,
        "grid_ids": [f"grid-{i}" for i in range(max(0, count))],
        "band_count": 5,
        "band_index": band,
        "policy": "high_quality",
        "weighting": "area",
        "metrics": metrics,
    }


def test_fixed_recent_rejects_equal_count_grid_swap(series: dict[str, Any]) -> None:
    first = _render_row()
    first["policy"] = "fixed_recent"
    second = _render_row()
    second.update(policy="fixed_recent", younger_bp=100, older_bp=200)
    second["grid_ids"] = ["grid-0", "different-grid"]
    with pytest.raises(ValueError, match="[Ff]ixed.*grid"):
        series["preflight_plot_rows"]([first, second], ("cereals",))


@pytest.mark.parametrize(
    "ids",
    [None, "grid-0", ["grid-0", "grid-0"], ["grid-0"], ["grid-0", 1], ["grid-0", ""]],
)
def test_preflight_rejects_invalid_grid_identity_count(
    series: dict[str, Any], ids: Any
) -> None:
    sample = _render_row()
    sample["grid_ids"] = ids
    with pytest.raises(ValueError, match="grid"):
        series["preflight_plot_rows"]([sample], ())


def test_fixed_recent_allows_missing_windows_and_empty_fixed_cohort(
    series: dict[str, Any],
) -> None:
    first = _render_row(count=0)
    first["policy"] = "fixed_recent"
    second = _render_row(count=0)
    second.update(policy="fixed_recent", younger_bp=200, older_bp=300)
    series["preflight_plot_rows"]([first, second], ())


def test_fixed_recent_rejects_nonempty_outside_recent_windows(
    series: dict[str, Any],
) -> None:
    sample = _render_row()
    sample.update(policy="fixed_recent", younger_bp=3200, older_bp=3700)
    with pytest.raises(ValueError, match="[Ff]ixed.*grid"):
        series["preflight_plot_rows"]([sample], ())


def test_available_policy_allows_grids_to_change(series: dict[str, Any]) -> None:
    first = _render_row()
    first["policy"] = "available"
    second = _render_row()
    second.update(policy="available", younger_bp=100, older_bp=200)
    second["grid_ids"] = ["grid-0", "different-grid"]
    series["preflight_plot_rows"]([first, second], ("cereals",))


def test_fixed_recent_grids_match_across_weightings(series: dict[str, Any]) -> None:
    area = _render_row()
    area["policy"] = "fixed_recent"
    equal = _render_row()
    equal.update(policy="fixed_recent", weighting="equal")
    equal["grid_ids"] = ["grid-0", "different-grid"]
    with pytest.raises(ValueError, match="[Ff]ixed.*grid"):
        series["preflight_plot_rows"]([area, equal], ())


def test_count_only_preflight_rejects_duplicate_windows(series: dict[str, Any]) -> None:
    first = _render_row()
    second = _render_row()
    with pytest.raises(ValueError, match="[Dd]uplicate.*window"):
        series["preflight_plot_rows"]([first, second], ())


@pytest.mark.parametrize(
    "relative", ["trajectories.csv", "agricultural-indicators/trajectories.csv"]
)
def test_retained_cohorts_pass_identity_preflight(
    series: dict[str, Any], relative: str
) -> None:
    report = (
        Path(__file__).resolve().parents[5]
        / "reports/science/swedish-landscape-history"
    )
    with (report / relative).open(newline="") as source:
        raw = list(csv.DictReader(source))
    rows = []
    for r in raw:
        item: dict[str, Any] = {
            key: int(r[key])
            for key in ("count", "band_count", "band_index", "younger_bp", "older_bp")
        }
        item.update(
            policy=r["policy"],
            weighting=r["weighting"],
            grid_ids=json.loads(r["grid_ids"]),
        )
        rows.append(item)
    assert len(rows) == 2250
    series["preflight_plot_rows"](rows, ())


@pytest.mark.parametrize(
    "figure", ["coverage_figure", "boundary_figure", "sensitivity_figure"]
)
def test_count_only_and_sensitivity_figures_refuse_invalid_support(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, figure: str
) -> None:
    pytest.importorskip("matplotlib.pyplot")
    repository = Path(__file__).resolve().parents[5]
    report = repository / "reports/science/swedish-landscape-history"
    monkeypatch.syspath_prepend(str(report))
    renderer = runpy.run_path(str(report / "render.py"))
    with pytest.raises(ValueError, match="count"):
        renderer[figure]([_render_row(count=-1)], tmp_path)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("entrypoint", ["render.py", "render_indicators.py"])
def test_cli_preflights_late_invalid_rows_before_creating_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, entrypoint: str
) -> None:
    pytest.importorskip("matplotlib.pyplot")
    repository = Path(__file__).resolve().parents[5]
    report = repository / "reports/science/swedish-landscape-history"
    monkeypatch.syspath_prepend(str(report))
    renderer = runpy.run_path(str(report / entrypoint))
    study = tmp_path / "study"
    study.mkdir()
    n = 2250 if entrypoint == "render_indicators.py" else 2
    rows = [_render_row(band=i) for i in range(n)]
    rows[-1]["count"] = -1
    rows[-1]["younger_bp"] = 11200
    rows[-1]["older_bp"] = 11700
    (study / "trajectories.json").write_text(json.dumps({"rows": rows}))
    output = tmp_path / "figures"
    args = [entrypoint, "--study", str(study), "--output", str(output)]
    if entrypoint == "render.py":
        args.extend(("--repository", str(tmp_path)))
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(ValueError, match="count"):
        renderer["main"]()
    assert not output.exists()


def test_indicator_axis_limit_is_checked_before_any_export(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("matplotlib.pyplot")
    report = (
        Path(__file__).resolve().parents[5]
        / "reports/science/swedish-landscape-history"
    )
    monkeypatch.syspath_prepend(str(report))
    renderer = runpy.run_path(str(report / "render_indicators.py"))
    study = tmp_path / "study"
    study.mkdir()
    rows = [_render_row(band=i) for i in range(2250)]
    rows[-1]["metrics"]["plantain"]["maximum"] = 2.1
    (study / "trajectories.json").write_text(json.dumps({"rows": rows}))
    output = tmp_path / "figures"
    monkeypatch.setattr(
        sys,
        "argv",
        ["render_indicators.py", "--study", str(study), "--output", str(output)],
    )
    with pytest.raises(ValueError, match="plantain axis"):
        renderer["main"]()
    assert not output.exists()


@pytest.mark.parametrize(
    "sample",
    [
        row(0, 100, 6.0, 7.0, 22.0),
        row(0, 100, 6.0, None, 22.0),
        row(0, 100, 6.0, 0.0, float("nan")),
        row(0, 100, None, None, None, 2),
        row(0, 100, 6.0, 0.0, 22.0, 0),
    ],
)
def test_unsupported_range_panels_refuse(
    series: dict[str, Any], sample: dict[str, Any]
) -> None:
    with pytest.raises(ValueError):
        series["envelope"]([sample], "cereals")


def test_right_axis_includes_extrema_beyond_the_mean(series: dict[str, Any]) -> None:
    assert series["range_ceiling"]([row(0, 100, 6.0, 0.0, 22.14)], "cereals") == 25.0
    assert series["range_ceiling"]([row(0, 100, 6.0, 0.0, 35.0)], "cereals") == 35.0
    assert series["range_ceiling"]([row(0, 100, 0.0, 0.0, 0.0)], "cereals") == 5.0
