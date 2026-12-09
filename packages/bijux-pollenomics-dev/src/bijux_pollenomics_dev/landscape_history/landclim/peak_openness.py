"""Compare native-window open-land peaks on fixed Swedish cell cohorts."""

from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from io import TextIOWrapper
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from .aggregation import band_index, cell_area_km2
from .inputs import WINDOWS, CellWindow

ARCHIVE = "data/landclim/raw/landclim_ii_reveals_results.zip"
RECENT = WINDOWS[:8]


def source_tokens(
    repository: Path, cells: tuple[CellWindow, ...]
) -> dict[tuple[str, tuple[int, int]], str]:
    """Read and reconcile the original OL literals for eligible recent cells."""
    eligible = {
        (cell.grid_id, (cell.younger_bp, cell.older_bp)): cell
        for cell in cells
        if cell.status == "eligible" and (cell.younger_bp, cell.older_bp) in RECENT
    }
    result: dict[tuple[str, tuple[int, int]], str] = {}
    with ZipFile(repository / ARCHIVE) as archive:
        for index, window in enumerate(RECENT, 1):
            member = f"LANDCLIMII.RV.means.JUN2021/TW{index}.RV.estimates.jun21.csv"
            with archive.open(member) as raw:
                for row in csv.DictReader(TextIOWrapper(raw, encoding="utf-8")):
                    key = (row["LCGRID_ID"], window)
                    if key not in eligible:
                        continue
                    if key in result:
                        raise ValueError("Duplicate native source cell/window")
                    value = row["OL"]
                    try:
                        parsed = Decimal(value)
                    except InvalidOperation as exc:
                        raise ValueError("Invalid native OL token") from exc
                    cell = eligible[key]
                    if (
                        not parsed.is_finite()
                        or parsed < 0
                        or parsed > 100
                        or float(parsed) != cell.estimates["OL"]
                        or float(row["latDD"]) != cell.latitude
                        or float(row["lonDD"]) != cell.longitude
                    ):
                        raise ValueError("Native OL token or coordinate differs")
                    result[key] = value
    if result.keys() != eligible.keys():
        raise ValueError("Eligible native source cell/window is missing")
    return result


def summarize_peaks(
    cells: tuple[CellWindow, ...], tokens: dict[tuple[str, tuple[int, int]], str]
) -> list[dict[str, Any]]:
    """Return exact source-token peaks and area shares for each fixed band."""
    lookup: dict[tuple[str, tuple[int, int]], CellWindow] = {}
    for cell in cells:
        key = (cell.grid_id, (cell.younger_bp, cell.older_bp))
        if key in lookup:
            raise ValueError("Duplicate grid/window")
        lookup[key] = cell
    grids = sorted({c.grid_id for c in cells if (c.younger_bp, c.older_bp) in RECENT})
    fixed = [
        grid
        for grid in grids
        if all(
            (grid, window) in lookup and lookup[grid, window].status == "eligible"
            for window in RECENT
        )
    ]
    output = []
    for band in range(5):
        selected = [
            grid
            for grid in fixed
            if band_index(lookup[grid, RECENT[0]].latitude, 5) == band
        ]
        if not selected:
            output.append(
                {
                    "band_index": band,
                    "south_latitude": 55 + 3 * band,
                    "north_latitude": 58 + 3 * band,
                    "status": "no_common_valid_cohort",
                    "grid_ids": [],
                    "regional_peak_windows": [],
                    "most_frequent_cell_peak_windows": [],
                    "maximum_peak_cell_area_windows": [],
                    "cell_peaks": [],
                    "windows": [],
                }
            )
            continue
        weights = {
            grid: Fraction.from_float(cell_area_km2(lookup[grid, RECENT[0]].latitude))
            for grid in selected
        }
        values: dict[tuple[str, tuple[int, int]], Fraction] = {}
        for grid in selected:
            for window in RECENT:
                cell = lookup[grid, window]
                if (cell.longitude, cell.latitude) != (
                    lookup[grid, RECENT[0]].longitude,
                    lookup[grid, RECENT[0]].latitude,
                ):
                    raise ValueError("Grid center changes between windows")
                try:
                    value = Decimal(tokens[grid, window])
                except (KeyError, InvalidOperation) as exc:
                    raise ValueError("Missing or invalid source token") from exc
                if (
                    not value.is_finite()
                    or not 0 <= value <= 100
                    or float(value) != cell.estimates["OL"]
                ):
                    raise ValueError("Native OL token differs")
                values[grid, window] = Fraction(value)
        cell_peaks = {
            grid: max(values[grid, window] for window in RECENT) for grid in selected
        }
        denominator = sum(weights.values(), Fraction(0))
        means = {
            window: sum(
                (weights[grid] * values[grid, window] for grid in selected), Fraction(0)
            )
            / denominator
            for window in RECENT
        }
        fractions = {
            window: sum(
                (
                    weights[grid]
                    for grid in selected
                    if values[grid, window] == cell_peaks[grid]
                ),
                Fraction(0),
            )
            / denominator
            for window in RECENT
        }
        counts = {
            window: sum(values[grid, window] == cell_peaks[grid] for grid in selected)
            for window in RECENT
        }
        output.append(
            {
                "band_index": band,
                "south_latitude": 55 + 3 * band,
                "north_latitude": 58 + 3 * band,
                "status": "available",
                "grid_ids": selected,
                "regional_peak_windows": [
                    list(w) for w in RECENT if means[w] == max(means.values())
                ],
                "most_frequent_cell_peak_windows": [
                    list(w) for w in RECENT if counts[w] == max(counts.values())
                ],
                "maximum_peak_cell_area_windows": [
                    list(w) for w in RECENT if fractions[w] == max(fractions.values())
                ],
                "cell_peaks": [
                    {
                        "grid_id": grid,
                        "peak_windows": [
                            list(w)
                            for w in RECENT
                            if values[grid, w] == cell_peaks[grid]
                        ],
                        "source_OL_tokens": [
                            {"window": list(w), "value": tokens[grid, w]}
                            for w in RECENT
                        ],
                    }
                    for grid in selected
                ],
                "windows": [
                    {
                        "window": list(w),
                        "regional_mean_pp": float(means[w]),
                        "peak_cell_count": counts[w],
                        "peak_cell_area_fraction": float(fractions[w]),
                    }
                    for w in RECENT
                ],
            }
        )
    return output
