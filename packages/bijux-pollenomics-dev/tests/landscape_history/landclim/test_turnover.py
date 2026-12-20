"""Fixed-support modeled-cover turnover and cancellation."""

import csv
from dataclasses import replace
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from bijux_pollenomics_dev.landscape_history.landclim.aggregation import cell_area_km2
from bijux_pollenomics_dev.landscape_history.landclim.classification import GROUPS, TAXA
from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
    WINDOWS,
    CellWindow,
    load_cells,
)
from bijux_pollenomics_dev.landscape_history.landclim.latitude_boundary import (
    sensitivity,
)
from bijux_pollenomics_dev.landscape_history.landclim.turnover import summarize_turnover


def cell(
    grid: str, latitude: float, window: tuple[int, int], first: float, second: float
) -> CellWindow:
    values = dict.fromkeys(TAXA, 0.0)
    values["Pinus"] = first
    values["Betula"] = second
    values["AL"] = values["OL"] = 0.0
    return CellWindow(
        grid, 15.5, latitude, window[0], window[1], "high", values, {}, "eligible", ""
    )


class TurnoverTests(unittest.TestCase):
    def test_retained_single_cell_has_no_spatial_cancellation(self) -> None:
        root = Path.cwd()
        source = (
            root / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
        )
        self.assertEqual(
            hashlib.sha256(source.read_bytes()).hexdigest(),
            "2c04cff11aee3ea191540ef00084854402f90ebe8c3b09e0605d22827d29b15e",
        )
        source_cells = load_cells(root)
        cells = tuple(row for row in source_cells if row.grid_id == "1030")
        self.assertEqual(len(cells), 25)
        rows = summarize_turnover(cells, (1200, 1700), (350, 700))
        populated = [row for row in rows if row["count"]]
        self.assertEqual(len(populated), 1)
        self.assertEqual(populated[0]["grid_ids"], ["1030"])
        self.assertEqual(populated[0]["cancellation_pp"], 0.0)

        boundary_cells = tuple(row for row in source_cells if row.grid_id == "927")
        boundary_rows = sensitivity(boundary_cells)
        self.assertEqual(len(boundary_rows), 5)
        self.assertTrue(all(row["grid_ids"] == ["927"] for row in boundary_rows))
        self.assertTrue(all(row["cancellation_pp"] == 0.0 for row in boundary_rows))

    def test_unequal_weight_cancellation_matches_exact_binary_inputs(self) -> None:
        cells = tuple(
            cell(grid, latitude, window, *(old if window != WINDOWS[0] else new))
            for grid, latitude, old, new in [
                ("a", 59.2, (100, 0), (0, 100)),
                ("b", 60.1, (0, 100), (100, 0)),
            ]
            for window in WINDOWS[:8]
        )
        weights = [
            Fraction.from_float(cell_area_km2(latitude)) for latitude in (59.2, 60.1)
        ]
        expected = 200 * min(weights) / sum(weights)
        forward = summarize_turnover(cells, WINDOWS[1], WINDOWS[0])[1]
        reverse = summarize_turnover(tuple(reversed(cells)), WINDOWS[0], WINDOWS[1])[1]
        self.assertAlmostEqual(forward["cancellation_pp"], float(expected), places=12)
        self.assertEqual(forward, reverse)
        self.assertGreater(forward["cancellation_pp"], 0.0)

    def test_concordant_changes_do_not_cancel_across_cells(self) -> None:
        cells = tuple(
            cell(grid, latitude, window, *(old if window != WINDOWS[0] else new))
            for grid, latitude, old, new in [
                ("a", 59.2, (100, 0), (20, 80)),
                ("b", 60.1, (70, 30), (10, 90)),
            ]
            for window in WINDOWS[:8]
        )
        result = summarize_turnover(cells, WINDOWS[1], WINDOWS[0])[1]
        self.assertEqual(result["count"], 2)
        self.assertGreater(result["within_cell_pp"], 0.0)
        self.assertEqual(result["cancellation_pp"], 0.0)

    def test_opposite_changes_survive_cell_averaging_and_reverse(self) -> None:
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

    def test_actual_source_and_fixed_cohort(self) -> None:
        rows = summarize_turnover(load_cells(Path.cwd()), WINDOWS[1], WINDOWS[0])
        self.assertEqual([row["count"] for row in rows], [8, 5, 4, 0, 4])
        self.assertAlmostEqual(rows[1]["within_cell_pp"], 14.8377, places=4)
        self.assertAlmostEqual(rows[1]["band_mean_pp"], 6.7513, places=4)
        for row in rows:
            if row["count"]:
                self.assertGreaterEqual(
                    row["within_cell_pp"] + 1e-12, row["band_mean_pp"]
                )

    def test_retained_turnover_receipt_keeps_its_original_rounding(self) -> None:
        path = Path("reports/science/swedish-landscape-history/turnover/result.json")
        retained_bytes = path.read_bytes()
        self.assertEqual(
            hashlib.sha256(retained_bytes).hexdigest(),
            "57faf3e1308277501c3f7247e00d33e4039c4fb6de9146fda7cce002fef43f78",
        )
        retained = json.loads(retained_bytes)["bands"]
        current = summarize_turnover(load_cells(Path.cwd()), WINDOWS[1], WINDOWS[0])
        self.assertEqual(len(retained), len(current))
        for old, new in zip(retained, current, strict=True):
            self.assertEqual(
                {k: v for k, v in old.items() if k != "cancellation_pp"},
                {k: v for k, v in new.items() if k != "cancellation_pp"},
            )
            if old["within_cell_pp"] is None:
                self.assertIsNone(old["cancellation_pp"])
                self.assertIsNone(new["cancellation_pp"])
            else:
                self.assertEqual(
                    old["cancellation_pp"], old["within_cell_pp"] - old["band_mean_pp"]
                )
                self.assertGreaterEqual(new["cancellation_pp"], 0.0)
                self.assertAlmostEqual(
                    old["cancellation_pp"], new["cancellation_pp"], places=12
                )

    def test_runtime_location_can_be_outside_the_repository_source_tree(self) -> None:
        from bijux_pollenomics_dev.landscape_history.landclim import turnover

        external = Path.cwd() / "artifacts/turnover-external-runtime/turnover.py"
        external.parent.mkdir(parents=True, exist_ok=True)
        external.write_bytes(Path(turnover.__file__).read_bytes())
        with patch.object(turnover, "__file__", str(external)):
            pins = turnover.calculation_pins(Path.cwd())
        self.assertEqual(
            pins[
                "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/turnover.py"
            ],
            hashlib.sha256(external.read_bytes()).hexdigest(),
        )
        self.assertIn(
            "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/modeled_context/contracts.py",
            pins,
        )

    def test_runtime_source_must_match_requested_repository(self) -> None:
        from bijux_pollenomics_dev.landscape_history.landclim import turnover

        external = Path.cwd() / "artifacts/turnover-external-runtime/other-turnover.py"
        external.parent.mkdir(parents=True, exist_ok=True)
        external.write_bytes(
            Path(turnover.__file__).read_bytes() + b"\n# different runtime\n"
        )
        with (
            patch.object(turnover, "__file__", str(external)),
            self.assertRaisesRegex(ValueError, "runtime source differs"),
        ):
            turnover.calculation_pins(Path.cwd())

    def test_repository_source_must_match_the_executed_runtime(self) -> None:
        from bijux_pollenomics_dev.landscape_history.landclim import turnover

        actual = Path.cwd()
        candidate = actual / "artifacts/turnover-external-runtime/other-repository"
        for name in turnover.calculation_pins(actual):
            target = candidate / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((actual / name).read_bytes())
        changed = (
            candidate
            / "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/modeled_context/contracts.py"
        )
        changed.write_bytes(changed.read_bytes() + b"\n# altered checkout\n")
        with self.assertRaisesRegex(ValueError, "runtime source differs.*contracts.py"):
            turnover.calculation_pins(candidate)

    def test_published_taxon_members_recompute_both_measures(self) -> None:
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
                weight * sum(map(abs, row)) / 2
                for weight, row in zip(weights, deltas, strict=True)
            ) / sum(weights)
            between = sum(
                abs(
                    sum(
                        weight * row[i]
                        for weight, row in zip(weights, deltas, strict=True)
                    )
                )
                for i in range(len(GROUPS))
            ) / (2 * sum(weights))
            self.assertAlmostEqual(within, band["within_cell_pp"], places=10)
            self.assertAlmostEqual(between, band["band_mean_pp"], places=10)

    def test_ineligible_cell_cannot_enter_fixed_cohort(self) -> None:
        cells = tuple(cell("a", 59.5, w, 50, 50) for w in WINDOWS[:8])
        cells = cells[:-1] + (replace(cells[-1], status="no_data"),)
        self.assertEqual(
            summarize_turnover(cells, WINDOWS[1], WINDOWS[0])[1]["count"], 0
        )


if __name__ == "__main__":
    unittest.main()
