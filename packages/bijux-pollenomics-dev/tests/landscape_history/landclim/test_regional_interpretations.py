"""Verify the regional interpretation against the released source tables."""

import csv
import io
import math
from pathlib import Path
from zipfile import ZipFile

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.directional_change import (
    summarize_directions,
)
from bijux_pollenomics_dev.landscape_history.landclim.inputs import WINDOWS, load_cells

ROOT = Path.cwd()
REPORT = ROOT / "reports/science/swedish-landscape-history/regional-interpretations.md"


def test_fixed_pair_and_refused_band() -> None:
    """Check reader rows with native source cells and reverse the contrast."""
    cells = load_cells(ROOT)
    forward = summarize_directions(cells, WINDOWS[1], WINDOWS[0])
    reverse = summarize_directions(cells, WINDOWS[0], WINDOWS[1])
    text = REPORT.read_text()
    with ZipFile(ROOT / "data/landclim/raw/landclim_ii_reveals_results.zip") as archive:
        tables = []
        for index in (2, 1):
            path = f"LANDCLIMII.RV.means.JUN2021/TW{index}.RV.estimates.jun21.csv"
            with archive.open(path) as stream:
                tables.append(
                    {
                        row["LCGRID_ID"]: row
                        for row in csv.DictReader(
                            io.TextIOWrapper(stream, encoding="utf-8-sig")
                        )
                    }
                )
    for row, back in zip(forward, reverse, strict=True):
        grids = row["grid_ids"]
        if not grids:
            assert row["south_latitude"] == 64
            assert row["within_cell_pp"] is None and back["groups"] is None
            assert (
                "| 64–67°N | none | unavailable | unavailable | unavailable | unavailable |"
                in text
            )
            continue
        weights = [
            math.cos(math.radians(float(tables[0][grid]["latDD"]))) for grid in grids
        ]
        means = [
            sum(
                w * float(table[grid]["OL"])
                for w, grid in zip(weights, grids, strict=True)
            )
            / sum(weights)
            for table in tables
        ]
        signed = means[1] - means[0]
        band = f"{row['south_latitude']}–{row['north_latitude']}°N"
        expected = (
            f"| {band} | {', '.join(grids)} | {signed:+.3f} | "
            f"{row['within_cell_pp']:.3f} | {row['band_mean_pp']:.3f} | "
            f"{row['cancellation_pp']:.3f} |"
        )
        assert expected in text
        assert row["within_cell_pp"] == pytest.approx(back["within_cell_pp"])
        for group in row["groups"]:
            assert row["groups"][group]["signed_pp"] == pytest.approx(
                -back["groups"][group]["signed_pp"]
            )
        ratios = []
        mean_ratios = []
        for table in tables:
            ratio = (
                100
                * sum(
                    w * float(table[g]["AL"])
                    for w, g in zip(weights, grids, strict=True)
                )
                / sum(
                    w * float(table[g]["OL"])
                    for w, g in zip(weights, grids, strict=True)
                )
            )
            mean_ratio = (
                100
                * sum(
                    w * float(table[g]["AL"]) / float(table[g]["OL"])
                    for w, g in zip(weights, grids, strict=True)
                )
                / sum(weights)
            )
            ratios.append(ratio)
            mean_ratios.append(mean_ratio)
        assert (
            f"| {band} | {ratios[0]:.3f} → {ratios[1]:.3f} | "
            f"{mean_ratios[0]:.3f} → {mean_ratios[1]:.3f} |"
        ) in text
