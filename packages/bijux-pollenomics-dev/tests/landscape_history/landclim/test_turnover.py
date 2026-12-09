"""Fixed-support modeled-cover turnover and cancellation."""

import csv
import io
import math
import unittest
from zipfile import ZipFile
from dataclasses import replace
from pathlib import Path

from bijux_pollenomics_dev.landscape_history.landclim.classification import GROUPS, TAXA
from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
    CellWindow,
    WINDOWS,
    load_cells,
)
from bijux_pollenomics_dev.landscape_history.landclim.turnover import summarize_turnover


def cell(grid, latitude, window, first, second):
    values = dict.fromkeys(TAXA, 0.0)
    values["Pinus"] = first
    values["Betula"] = second
    values["AL"] = values["OL"] = 0.0
    return CellWindow(grid, 15.5, latitude, *window, "high", values, {}, "eligible", "")


class TurnoverTests(unittest.TestCase):
    def test_opposite_changes_survive_cell_averaging_and_reverse(self):
        cells = tuple(
            cell(grid, 59.5, window, *(old if window != WINDOWS[0] else new))
            for grid, old, new in [("a", (100, 0), (0, 100)), ("b", (0, 100), (100, 0))]
            for window in WINDOWS[:8]
        )
        forward = summarize_turnover(cells, WINDOWS[1], WINDOWS[0])[1]
        reverse = summarize_turnover(cells, WINDOWS[0], WINDOWS[1])[1]
        self.assertAlmostEqual(forward["within_cell_pp"], 100)
        self.assertAlmostEqual(forward["band_mean_pp"], 0)
        self.assertEqual(forward, reverse)
        missing = summarize_turnover(cells, WINDOWS[1], WINDOWS[0])[3]
        self.assertIsNone(missing["within_cell_pp"])
        self.assertEqual(missing["reason"], "no_common_valid_cohort")

    def test_actual_source_and_fixed_cohort(self):
        rows = summarize_turnover(load_cells(Path.cwd()), WINDOWS[1], WINDOWS[0])
        self.assertEqual([row["count"] for row in rows], [8, 5, 4, 0, 4])
        self.assertAlmostEqual(rows[1]["within_cell_pp"], 14.8377, places=4)
        self.assertAlmostEqual(rows[1]["band_mean_pp"], 6.7513, places=4)
        for row in rows:
            if row["count"]:
                self.assertGreaterEqual(
                    row["within_cell_pp"] + 1e-12, row["band_mean_pp"]
                )

    def test_published_taxon_members_recompute_both_measures(self):
        root = Path.cwd()
        bands = summarize_turnover(load_cells(root), WINDOWS[1], WINDOWS[0])
        archive = root / "data/landclim/raw/landclim_ii_reveals_results.zip"
        native = []
        with ZipFile(archive) as source:
            for window in (2, 1):
                name = f"LANDCLIMII.RV.means.JUN2021/TW{window}.RV.estimates.jun21.csv"
                with source.open(name) as member:
                    rows = csv.DictReader(
                        io.TextIOWrapper(member, encoding="utf-8-sig")
                    )
                    native.append({row["LCGRID_ID"]: row for row in rows})
        for band in bands:
            ids = band["grid_ids"]
            if not ids:
                continue
            weights = [
                math.cos(math.radians(float(native[0][grid]["latDD"]))) for grid in ids
            ]
            deltas = [
                [
                    sum(
                        float(native[1][grid][taxon]) - float(native[0][grid][taxon])
                        for taxon in group
                    )
                    for group in GROUPS.values()
                ]
                for grid in ids
            ]
            within = sum(
                weight * sum(map(abs, row)) / 2 for weight, row in zip(weights, deltas)
            ) / sum(weights)
            between = sum(
                abs(sum(weight * row[i] for weight, row in zip(weights, deltas)))
                for i in range(len(GROUPS))
            ) / (2 * sum(weights))
            self.assertAlmostEqual(within, band["within_cell_pp"], places=10)
            self.assertAlmostEqual(between, band["band_mean_pp"], places=10)

    def test_ineligible_cell_cannot_enter_fixed_cohort(self):
        cells = tuple(cell("a", 59.5, w, 50, 50) for w in WINDOWS[:8])
        cells = cells[:-1] + (replace(cells[-1], status="no_data"),)
        self.assertEqual(
            summarize_turnover(cells, WINDOWS[1], WINDOWS[0])[1]["count"], 0
        )


if __name__ == "__main__":
    unittest.main()
