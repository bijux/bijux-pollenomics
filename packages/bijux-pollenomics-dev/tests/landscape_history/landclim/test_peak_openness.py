"""Keep source-token ties and the fixed cohort in peak comparisons."""

from decimal import Decimal

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.inputs import WINDOWS, CellWindow
from bijux_pollenomics_dev.landscape_history.landclim.peak_openness import (
    summarize_peaks,
)


def test_near_ties_and_equal_cell_peaks_remain_distinct() -> None:
    cells = []
    tokens = {}
    for grid, series in (
        ("a", ["1.000000000000001", "1", "1", "1", "1", "1", "1", "1"]),
        ("b", ["2", "2", "2", "2", "2", "2", "2", "2"]),
    ):
        for window, value in zip(WINDOWS[:8], series, strict=True):
            cells.append(
                CellWindow(
                    grid,
                    12.5,
                    56.5,
                    *window,
                    "high",
                    {"OL": float(Decimal(value))},
                    {},
                    "eligible",
                    "",
                )
            )
            tokens[(grid, window)] = value
    output = summarize_peaks(tuple(cells), tokens)
    south = output[0]
    assert south["regional_peak_windows"] == [list(WINDOWS[0])]
    assert south["cell_peaks"][0]["peak_windows"] == [list(WINDOWS[0])]
    assert south["cell_peaks"][1]["peak_windows"] == [list(w) for w in WINDOWS[:8]]
    assert south["windows"][0]["peak_cell_area_fraction"] == 1
    assert south["windows"][1]["peak_cell_area_fraction"] == pytest.approx(0.5)
    assert output[3]["status"] == "no_common_valid_cohort"
    assert output[3]["regional_peak_windows"] == []


def test_regional_peak_can_differ_from_most_common_cell_peak() -> None:
    cells = []
    tokens = {}
    for grid, series in (("a", ["100", "0"]), ("b", ["0", "40"]), ("c", ["0", "40"])):
        for index, window in enumerate(WINDOWS[:8]):
            value = series[index] if index < 2 else "0"
            cells.append(
                CellWindow(
                    grid,
                    12.5,
                    56.5,
                    *window,
                    "high",
                    {"OL": float(value)},
                    {},
                    "eligible",
                    "",
                )
            )
            tokens[grid, window] = value
    south = summarize_peaks(tuple(cells), tokens)[0]
    assert south["regional_peak_windows"] == [list(WINDOWS[0])]
    assert south["most_frequent_cell_peak_windows"] == [list(WINDOWS[1])]
    assert south["windows"][0]["peak_cell_count"] == 1
    assert south["windows"][1]["peak_cell_count"] == 2


def test_constant_source_series_retains_every_window_tie() -> None:
    cells = tuple(
        CellWindow("a", 12.5, 56.5, *w, "high", {"OL": 4.0}, {}, "eligible", "")
        for w in WINDOWS[:8]
    )
    tokens = {("a", w): "4.000" for w in WINDOWS[:8]}
    south = summarize_peaks(cells, tokens)[0]
    assert south["regional_peak_windows"] == [list(w) for w in WINDOWS[:8]]
    assert south["cell_peaks"][0]["peak_windows"] == [list(w) for w in WINDOWS[:8]]
    assert all(row["peak_cell_area_fraction"] == 1 for row in south["windows"])


def test_real_native_tokens_reproduce_mid_sweden_peak_contrast() -> None:
    import csv
    from io import TextIOWrapper
    from math import cos, fsum, radians
    from pathlib import Path
    from zipfile import ZipFile

    from bijux_pollenomics_dev.landscape_history.landclim.inputs import load_cells
    from bijux_pollenomics_dev.landscape_history.landclim.peak_openness import (
        ARCHIVE,
        source_tokens,
    )

    root = Path(__file__).resolve().parents[5]
    cells = load_cells(root)
    tokens = source_tokens(root, cells)
    assert len(tokens) == 203
    band = summarize_peaks(cells, tokens)[2]
    wrong = dict(tokens)
    wrong["1082", WINDOWS[0]] = "999"
    with pytest.raises(ValueError, match="token differs"):
        summarize_peaks(cells, wrong)
    assert band["grid_ids"] == ["1082", "1128", "1178", "1180"]
    assert band["regional_peak_windows"] == [[100, 350]]
    assert band["most_frequent_cell_peak_windows"] == [[0, 100]]
    native: dict[tuple[str, int], Decimal] = {}
    with ZipFile(root / ARCHIVE) as archive:
        for i in range(1, 9):
            name = f"LANDCLIMII.RV.means.JUN2021/TW{i}.RV.estimates.jun21.csv"
            with archive.open(name) as stream:
                for row in csv.DictReader(TextIOWrapper(stream, encoding="utf-8")):
                    if row["LCGRID_ID"] in band["grid_ids"]:
                        native[row["LCGRID_ID"], i] = Decimal(row["OL"])
    centers = {c.grid_id: c.latitude for c in cells}
    weights = {grid: cos(radians(centers[grid])) for grid in band["grid_ids"]}
    means = {
        i: fsum(weights[g] * float(native[g, i]) for g in weights)
        / fsum(weights.values())
        for i in range(1, 9)
    }
    assert max(means, key=lambda i: means[i]) == 2
    peaks = {
        grid: [
            i
            for i in range(1, 9)
            if native[grid, i] == max(native[grid, j] for j in range(1, 9))
        ]
        for grid in weights
    }
    for i, window in enumerate(band["windows"], 1):
        assert window["regional_mean_pp"] == pytest.approx(means[i], abs=1e-12)
        assert window["peak_cell_count"] == sum(i in p for p in peaks.values())
        assert window["peak_cell_area_fraction"] == pytest.approx(
            fsum(weights[g] for g in weights if i in peaks[g]) / fsum(weights.values()),
            abs=1e-12,
        )
