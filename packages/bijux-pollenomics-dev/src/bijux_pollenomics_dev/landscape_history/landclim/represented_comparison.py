"""Whole-cell comparisons on matched Swedish-centred modeled source support."""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
import hashlib
import importlib
from pathlib import Path
from typing import Any

from .aggregation import cell_area_km2
from .classification import classify_means
from .exclusion_witness import CellChange, minimum_exclusion
from .inputs import WINDOWS, load_cells
from .paired_sensitivity import diagnostic


def represented_comparison(repository: Path) -> dict[str, Any]:
    """Reconcile retained sources and return three explicit whole-cell rosters.

    Exact arithmetic starts with the represented binary64 areas and decoded
    values; it does not certify the upstream floating-point calculations.
    """
    repository = repository.resolve()
    owners = (
        "aggregation",
        "classification",
        "exclusion_witness",
        "inputs",
        "paired_sensitivity",
        "represented_comparison",
    )
    paths = {}
    for name in owners:
        module = importlib.import_module(
            f"bijux_pollenomics_dev.landscape_history.landclim.{name}"
        )
        if module.__file__ is None:
            raise ValueError(f"Calculation owner has no file: {name}")
        path = Path(module.__file__).resolve()
        expected = (
            repository
            / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim"
            / f"{name}.py"
        )
        if (
            expected.is_symlink()
            or not expected.resolve().is_relative_to(repository)
            or path != expected.resolve()
        ):
            raise ValueError(f"Calculation owner outside requested checkout: {name}")
        paths[name] = path
    owner_pins = {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in paths.items()
    }
    source = diagnostic(repository)
    cells = load_cells(repository)
    by_grid: dict[str, dict[tuple[int, int], Any]] = defaultdict(dict)
    for cell in cells:
        window_key = (cell.younger_bp, cell.older_bp)
        if window_key in by_grid[cell.grid_id]:
            raise ValueError("Duplicate grid-window identity")
        by_grid[cell.grid_id][window_key] = cell
    recent = ((0, 100), (100, 350))
    support = []
    for grid_id, windows in sorted(by_grid.items()):
        for window in recent:
            support_cell = windows.get(window)
            if support_cell is None:
                support.append(
                    {
                        "grid_id": grid_id,
                        "younger_bp": window[0],
                        "older_bp": window[1],
                        "status": "missing_window",
                        "reason": "missing_source_window",
                        "source_OL": None,
                        "source_AL": None,
                    }
                )
                continue
            values = (
                classify_means(support_cell.estimates)
                if support_cell.status == "eligible"
                else {"source_OL": None, "source_AL": None}
            )
            support.append(
                {
                    "grid_id": grid_id,
                    "younger_bp": window[0],
                    "older_bp": window[1],
                    "status": support_cell.status,
                    "reason": support_cell.reason,
                    "source_OL": values["source_OL"],
                    "source_AL": values["source_AL"],
                }
            )
    paired = sorted(
        key
        for key, windows in by_grid.items()
        if all(w in windows and windows[w].status == "eligible" for w in recent)
    )
    high = [
        key for key in paired if all(by_grid[key][w].quality == "high" for w in recent)
    ]
    fixed = [
        key
        for key in paired
        if all(
            w in by_grid[key] and by_grid[key][w].status == "eligible"
            for w in WINDOWS[:8]
        )
    ]
    result: dict[str, Any] = {
        "source_identity": source["input_sha256"],
        "published_source_sha256": source["published_source_sha256"],
        "cohorts": {},
        "support": support,
    }
    for name, keys in (
        ("fixed_recent", fixed),
        ("endpoint_pair", paired),
        ("both_high", high),
    ):
        if not keys:
            raise ValueError("Empty matched cohort")
        denominator = Fraction()
        sums = {
            metric: [Fraction(), Fraction()] for metric in ("source_OL", "source_AL")
        }
        changes: dict[str, list[CellChange]] = {metric: [] for metric in sums}
        members = []
        for key in keys:
            younger, older = (by_grid[key][window] for window in recent)
            if (younger.latitude, younger.longitude) != (
                older.latitude,
                older.longitude,
            ):
                raise ValueError("Cell center changed across windows")
            weight = Fraction.from_float(cell_area_km2(younger.latitude))
            denominator += weight
            yvalues, ovalues = (
                classify_means(younger.estimates),
                classify_means(older.estimates),
            )
            row: dict[str, Any] = {
                "grid_id": key,
                "latitude_degrees": younger.latitude,
                "weight_km2": float(weight),
            }
            for metric in sums:
                yvalue, ovalue = yvalues[metric], ovalues[metric]
                if yvalue is None or ovalue is None:
                    raise ValueError("Eligible cell has missing modeled value")
                y, o = (
                    Fraction.from_float(float(yvalue)),
                    Fraction.from_float(float(ovalue)),
                )
                sums[metric][0] += weight * y
                sums[metric][1] += weight * o
                changes[metric].append(CellChange(key, weight, y - o))
                row[metric] = {"younger": float(y), "older": float(o)}
            members.append(row)
        metrics = {}
        for metric, (younger_sum, older_sum) in sums.items():
            total = younger_sum - older_sum
            witness = minimum_exclusion(tuple(changes[metric]))
            retained_sum = sum(
                (
                    c.weight * c.change
                    for c in changes[metric]
                    if witness is not None and c.key not in witness
                ),
                Fraction(),
            )
            retained_weight = sum(
                (
                    c.weight
                    for c in changes[metric]
                    if witness is not None and c.key not in witness
                ),
                Fraction(),
            )
            metrics[metric] = {
                "younger_numerator": str(younger_sum),
                "older_numerator": str(older_sum),
                "younger_mean": float(younger_sum / denominator),
                "older_mean": float(older_sum / denominator),
                "change_pp": float(total / denominator),
                "exclusion_status": "initial_zero"
                if total == 0
                else "impossible"
                if witness is None
                else "strict_reversal",
                "omitted_grid_ids": list(witness) if witness is not None else [],
                "omitted_weight_km2": float(denominator - retained_weight)
                if witness is not None
                else None,
                "retained_weight_km2": float(retained_weight)
                if witness is not None
                else None,
                "retained_change_pp": float(retained_sum / retained_weight)
                if witness is not None
                else None,
            }
        result["cohorts"][name] = {
            "grid_ids": keys,
            "weight_denominator": str(denominator),
            "members": members,
            "metrics": metrics,
        }
    for path, expected in {
        **source["input_sha256"],
        **source["published_source_sha256"],
    }.items():
        if hashlib.sha256((repository / path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Source changed while calculating: {path}")
    if {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in paths.items()
    } != owner_pins:
        raise ValueError("Calculation owner changed during analysis")
    result["direct_owner_sha256"] = owner_pins
    return result
