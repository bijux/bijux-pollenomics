"""Trace the southern matched-cell comparison to published source tokens."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from decimal import Decimal
import hashlib
from io import TextIOWrapper
import json
from math import fsum, isclose
from pathlib import Path
import sys
from typing import TypedDict
from zipfile import ZipFile

from bijux_pollenomics.collection.intake.workbooks import read_xlsx_sheet_rows
from bijux_pollenomics.collection.sources.landclim.quality import (
    _required_landclim_ii_quality_class,
    landclim_ii_quality_lookup,
)

from .aggregation import cell_area_km2
from .classification import GROUPS, classify_means
from .inputs import CellWindow, load_cells
from .paired_sensitivity import diagnostic

ARCHIVE = Path("data/landclim/raw/landclim_ii_reveals_results.zip")
QUALITY = Path("data/landclim/raw/landclim_ii_grid_cell_quality.xlsx")
SOURCE_HASHES = {
    ARCHIVE: "c585f0691ad95342b8aba083b90fe91dc398f985b6b7fbc19561299389c4fb86",
    QUALITY: "6b805ee27f07d3d047bb785ae5315388b1d3a4b123d510a27f77a86915bc7488",
}
GRIDS = ("779", "829", "830", "831", "832", "878", "880", "882")
WINDOWS = ((2, "100-350 BP", "E"), (1, "0-100 BP", "D"))
VARIABLES = ("OL", "AL", "Secale", "Cerealia.t")


@dataclass(frozen=True)
class SourceCell:
    """Native published values and their exact source positions."""

    grid_id: str
    window: str
    latitude: float
    weight_km2: float
    quality: str
    quality_locator: str
    mean_locator: str
    se_locator: str
    values: dict[str, str]
    standard_errors: dict[str, str]


@dataclass(frozen=True)
class SourceEvidence:
    """One explicit matched cohort and its reconciled modeled changes."""

    rows: tuple[SourceCell, ...]
    changes: dict[str, float]


class MedianSummary(TypedDict):
    """Different summaries over one fixed, paired source cohort."""

    grid_ids: list[str]
    older_window: str
    younger_window: str
    median_change_pp: dict[str, str]
    weighted_mean_change_pp: dict[str, float]
    median_rule: str
    source_archive_sha256: str
    quality_workbook_sha256: str


def _hashes(root: Path) -> dict[Path, str]:
    return {
        path: hashlib.sha256((root / path).read_bytes()).hexdigest()
        for path in SOURCE_HASHES
    }


def _read_member(
    archive: ZipFile, member: str
) -> dict[str, tuple[int, dict[str, str]]]:
    result = {}
    with archive.open(member) as raw:
        for number, row in enumerate(
            csv.DictReader(TextIOWrapper(raw, encoding="utf-8")), 2
        ):
            grid = row["LCGRID_ID"]
            if grid in GRIDS:
                if grid in result:
                    raise ValueError(f"Duplicate source cell: {member} {grid}")
                result[grid] = (number, row)
    if set(result) != set(GRIDS):
        raise ValueError(f"Missing source cell: {member}")
    return result


def _reconcile_source(row: dict[str, str], cell: CellWindow, *, errors: bool) -> None:
    actual = cell.standard_errors if errors else cell.estimates
    if float(row["lonDD"]) != cell.longitude or float(row["latDD"]) != cell.latitude:
        raise ValueError("Native cell coordinates differ")
    for name in VARIABLES:
        number = Decimal(row[name])
        if (
            not number.is_finite()
            or number < 0
            or not isclose(float(number), actual[name], abs_tol=1e-8, rel_tol=0)
        ):
            raise ValueError(f"Native {name} differs from retained source")
    if not errors and not isclose(
        float(Decimal(row["Secale"]) + Decimal(row["Cerealia.t"])),
        float(Decimal(row["AL"])),
        abs_tol=1e-8,
        rel_tol=0,
    ):
        raise ValueError("Cereal component total differs")


def build_evidence(repository: Path) -> SourceEvidence:
    """Reconcile source literals, quality and weighted changes before rendering."""
    root = repository.resolve()
    if _hashes(root) != SOURCE_HASHES:
        raise ValueError("Published source identity changed")
    report = diagnostic(root, cereal_components=True)
    band = next(
        b for b in report["bands"] if b["band_count"] == 5 and b["band_index"] == 0
    )
    if band["matched_grid_ids"] != list(GRIDS) or band["matched_quality"] != {
        "high": 8,
        "low": 0,
    }:
        raise ValueError("Southern matched support changed")
    cells = {
        (c.grid_id, f"{c.younger_bp}-{c.older_bp} BP"): c for c in load_cells(root)
    }
    quality = landclim_ii_quality_lookup(root / QUALITY)
    sheet = read_xlsx_sheet_rows(root / QUALITY, "GC_quality_by_TW")
    quality_rows = {str(row[0]): i for i, row in enumerate(sheet[1:], 2)}
    if any(grid not in quality_rows for grid in GRIDS):
        raise ValueError("Missing source quality row")
    rows = []
    with ZipFile(root / ARCHIVE) as archive:
        for tw, window, column in WINDOWS:
            mean_name = f"LANDCLIMII.RV.means.JUN2021/TW{tw}.RV.estimates.jun21.csv"
            se_name = f"LANDCLIMII.RV.standarderrors.JUN2021/TW{tw}.RV.standarderrors.jun21.csv"
            means, errors = (
                _read_member(archive, mean_name),
                _read_member(archive, se_name),
            )
            for grid in GRIDS:
                cell = cells[grid, window]
                mean_number, mean = means[grid]
                se_number, se = errors[grid]
                source_quality = _required_landclim_ii_quality_class(
                    quality,
                    grid_id=grid,
                    time_window=window,
                    longitude_token=mean["lonDD"],
                    latitude_token=mean["latDD"],
                )
                if (
                    cell.status != "eligible"
                    or cell.quality != "high"
                    or source_quality != "high"
                ):
                    raise ValueError(
                        f"Source quality or eligibility changed: {grid} {window}"
                    )
                _reconcile_source(mean, cell, errors=False)
                _reconcile_source(se, cell, errors=True)
                rows.append(
                    SourceCell(
                        grid,
                        window,
                        cell.latitude,
                        cell_area_km2(cell.latitude),
                        "high",
                        f"GC_quality_by_TW!{column}{quality_rows[grid]}",
                        f"{mean_name}!row={mean_number}",
                        f"{se_name}!row={se_number}",
                        {name: mean[name] for name in VARIABLES},
                        {name: se[name] for name in VARIABLES},
                    )
                )
    changes = {}
    for name, metric in (
        ("OL", "source_OL"),
        ("AL", "cereals"),
        ("Secale", "rye"),
        ("Cerealia.t", "other_cereals"),
    ):
        older, younger = rows[:8], rows[8:]
        denominator = fsum(row.weight_km2 for row in older)
        change = (
            fsum(
                a.weight_km2 * float(Decimal(b.values[name]) - Decimal(a.values[name]))
                for a, b in zip(older, younger, strict=True)
            )
            / denominator
        )
        expected = band["metrics"][metric]["matched_change_pp"]
        if not isclose(change, expected, abs_tol=1e-8, rel_tol=0):
            raise ValueError(f"Matched {name} change differs from diagnostic")
        changes[name] = change
    if _hashes(root) != SOURCE_HASHES:
        raise ValueError("Published source identity changed during reading")
    return SourceEvidence(tuple(rows), changes)


def median_cell_changes(evidence: SourceEvidence) -> MedianSummary:
    """Summarize the same eight source pairs without area-weighting the median."""
    pairs = {(row.grid_id, row.window): row for row in evidence.rows}
    expected = {(grid, window) for grid in GRIDS for _, window, _ in WINDOWS}
    if (
        len(evidence.rows) != len(expected)
        or set(pairs) != expected
        or any(row.quality != "high" for row in evidence.rows)
        or any(
            pairs[grid, "100-350 BP"].weight_km2 <= 0
            or pairs[grid, "100-350 BP"].weight_km2
            != pairs[grid, "0-100 BP"].weight_km2
            for grid in GRIDS
        )
    ):
        raise ValueError("Southern matched source cohort differs")
    medians: dict[str, str] = {}
    for name in VARIABLES:
        changes = [
            Decimal(pairs[grid, "0-100 BP"].values[name])
            - Decimal(pairs[grid, "100-350 BP"].values[name])
            for grid in GRIDS
        ]
        if any(not value.is_finite() for value in changes):
            raise ValueError("Nonfinite source cell change")
        weighted = fsum(
            pairs[grid, "100-350 BP"].weight_km2 * float(change)
            for grid, change in zip(GRIDS, changes, strict=True)
        ) / fsum(pairs[grid, "100-350 BP"].weight_km2 for grid in GRIDS)
        if not isclose(weighted, evidence.changes[name], rel_tol=0, abs_tol=1e-12):
            raise ValueError("Matched weighted change differs")
        changes.sort()
        medians[name] = str((changes[3] + changes[4]) / 2)
    return {
        "grid_ids": list(GRIDS),
        "older_window": "100-350 BP",
        "younger_window": "0-100 BP",
        "median_change_pp": medians,
        "weighted_mean_change_pp": evidence.changes,
        "median_rule": "midpoint of fourth and fifth sorted cell changes; unweighted",
        "source_archive_sha256": SOURCE_HASHES[ARCHIVE],
        "quality_workbook_sha256": SOURCE_HASHES[QUALITY],
    }


class TreeMetric(TypedDict):
    """Area-weighted means and their matched-window difference."""

    older_pp: float
    younger_pp: float
    change_pp: float


class TreeSourceRow(TypedDict):
    """Exact archive tokens and quality location for one cell and window."""

    grid_id: str
    window: str
    mean_locator: str
    quality_locator: str
    source_tokens: dict[str, str]


class TreeComparison(TypedDict):
    """Same-cohort tree proxy and native land-cover group comparison."""

    grid_ids: list[str]
    older_window: str
    younger_window: str
    metrics: dict[str, TreeMetric]
    tree_taxa: list[str]
    source_rows: list[TreeSourceRow]
    source_archive_sha256: str
    quality_workbook_sha256: str
    scope: str


def tree_class_comparison(repository: Path, evidence: SourceEvidence) -> TreeComparison:
    """Compare taxon-derived and native source groups on the same eight cells."""
    median_cell_changes(
        evidence
    )  # Recheck cohort, quality, weights and existing means.
    root = repository.resolve()
    if _hashes(root) != SOURCE_HASHES:
        raise ValueError("Published source identity changed")
    source_cells = {(c.grid_id, c.younger_bp, c.older_bp): c for c in load_cells(root)}
    taxa = GROUPS["conifers"] + GROUPS["broadleaved_trees"]
    selected: dict[tuple[str, str], dict[str, Decimal]] = {}
    source_tokens: dict[tuple[str, str], dict[str, str]] = {}
    with ZipFile(root / ARCHIVE) as archive:
        for tw, window, _ in WINDOWS:
            member = f"LANDCLIMII.RV.means.JUN2021/TW{tw}.RV.estimates.jun21.csv"
            source_rows = _read_member(archive, member)
            younger, older = (100, 350) if tw == 2 else (0, 100)
            for grid in GRIDS:
                _, source = source_rows[grid]
                cell = source_cells[grid, younger, older]
                native = {}
                for name in (*taxa, "ET", "ST", "OL"):
                    value = Decimal(source[name])
                    if (
                        not value.is_finite()
                        or value < 0
                        or not isclose(
                            float(value), cell.estimates[name], abs_tol=1e-8, rel_tol=0
                        )
                    ):
                        raise ValueError(f"Native {name} differs from retained source")
                    native[name] = value
                tree = sum((native[name] for name in taxa), Decimal(0))
                retained_tree = classify_means(cell.estimates)["tree_assigned"]
                if retained_tree is None or not isclose(
                    float(tree),
                    retained_tree,
                    abs_tol=1e-8,
                    rel_tol=0,
                ):
                    raise ValueError("Native tree proxy differs from retained source")
                source_tokens[grid, window] = {
                    name: source[name] for name in (*taxa, "ET", "ST", "OL")
                }
                selected[grid, window] = {
                    "tree_assigned": tree,
                    "ET": native["ET"],
                    "ST": native["ST"],
                    "OL": native["OL"],
                }
    pairs = {(row.grid_id, row.window): row for row in evidence.rows}
    denominator = fsum(pairs[grid, "100-350 BP"].weight_km2 for grid in GRIDS)
    metrics: dict[str, TreeMetric] = {}
    for name in ("tree_assigned", "ET", "ST", "OL"):
        means = [
            fsum(
                pairs[grid, "100-350 BP"].weight_km2
                * float(selected[grid, window][name])
                for grid in GRIDS
            )
            / denominator
            for window in ("100-350 BP", "0-100 BP")
        ]
        metrics[name] = {
            "older_pp": means[0],
            "younger_pp": means[1],
            "change_pp": means[1] - means[0],
        }
    if not isclose(
        metrics["OL"]["change_pp"], evidence.changes["OL"], abs_tol=1e-8, rel_tol=0
    ):
        raise ValueError("Native OL change differs from matched diagnostic")
    if _hashes(root) != SOURCE_HASHES:
        raise ValueError("Published source identity changed during reading")
    return {
        "grid_ids": list(GRIDS),
        "older_window": "100-350 BP",
        "younger_window": "0-100 BP",
        "metrics": metrics,
        "tree_taxa": list(taxa),
        "source_rows": [
            {
                "grid_id": row.grid_id,
                "window": row.window,
                "mean_locator": row.mean_locator,
                "quality_locator": row.quality_locator,
                "source_tokens": source_tokens[row.grid_id, row.window],
            }
            for row in evidence.rows
        ],
        "source_archive_sha256": SOURCE_HASHES[ARCHIVE],
        "quality_workbook_sha256": SOURCE_HASHES[QUALITY],
        "scope": "Same eight Swedish-centre whole cells; modeled cover, not measured forest. ET/ST include tall-shrub PFTs.",
    }


def main() -> None:
    """Print a compact CSV of source tokens; never overwrite source files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--median-cell-change",
        action="store_true",
        help="print a same-cohort unweighted cell median and weighted mean as JSON",
    )
    modes.add_argument(
        "--tree-class-comparison",
        action="store_true",
        help="compare taxon proxy with native PFT groups on matched cells as JSON",
    )
    args = parser.parse_args()
    result = build_evidence(args.repository)
    if args.tree_class_comparison:
        print(
            json.dumps(
                tree_class_comparison(args.repository, result), indent=2, sort_keys=True
            )
        )
        return
    if args.median_cell_change:
        print(json.dumps(median_cell_changes(result), indent=2, sort_keys=True))
        return
    denominator = fsum(
        row.weight_km2 for row in result.rows if row.window == "100-350 BP"
    )
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        (
            "grid_id",
            "window_bp1950",
            "latitude_degrees",
            "weight_km2",
            "cohort_weight_km2",
            "quality",
            "quality_locator",
            "mean_locator",
            "se_locator",
            *VARIABLES,
            *(f"{name}_se" for name in VARIABLES),
        )
    )
    for row in result.rows:
        writer.writerow(
            (
                row.grid_id,
                row.window,
                row.latitude,
                format(row.weight_km2, ".12g"),
                format(denominator, ".12g"),
                row.quality,
                row.quality_locator,
                row.mean_locator,
                row.se_locator,
                *(row.values[name] for name in VARIABLES),
                *(row.standard_errors[name] for name in VARIABLES),
            )
        )


if __name__ == "__main__":
    main()
