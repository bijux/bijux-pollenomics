"""Bind temporal contrasts to published grid histories and a separate sample roster."""

from __future__ import annotations

from fractions import Fraction
import hashlib
from pathlib import Path
import sys
from typing import Any

from . import contrast_calendar, contrast_sample_source
from .aggregation import cell_area_km2
from .inputs import WINDOWS
from .published_cell_histories import histories
from .represented_comparison import represented_comparison

_METRICS = ("source_OL", "source_AL")
_PRIMARY = (WINDOWS[0], WINDOWS[1])
_PREINDUSTRIAL = (WINDOWS[2], WINDOWS[3])
_LONGER = ((WINDOWS[0], WINDOWS[2]), (WINDOWS[0], WINDOWS[7]))


def _grid_rows(grid: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Refuse mixed grid owners or an incomplete native-window roster."""
    if any(row["grid_id"] != grid for row in rows):
        raise ValueError("Grid history contains a different source owner")
    keys = [(row["younger_bp"], row["older_bp"]) for row in rows]
    if len(keys) != len(WINDOWS) or set(keys) != set(WINDOWS):
        raise ValueError("Grid history differs from the published window roster")
    return sorted(rows, key=lambda row: row["younger_bp"])


def _paired_change(
    younger: dict[str, Any], older: dict[str, Any], metric: str
) -> float | None:
    if younger["status"] != "eligible" or older["status"] != "eligible":
        return None
    return float(Fraction(younger[metric]) - Fraction(older[metric]))


def source_contrasts(repository: Path) -> dict[str, Any]:
    """Reconcile source owners and emit conditional temporal comparisons."""
    root = repository.resolve()
    directory = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim"
    )
    owners = (sys.modules[__name__], contrast_calendar, contrast_sample_source)
    pins: dict[str, str] = {}
    for owner in owners:
        if owner.__file__ is None:
            raise ValueError("Contrast owner has no source identity")
        actual = Path(owner.__file__).resolve()
        expected = directory / f"{owner.__name__.rsplit('.', 1)[-1]}.py"
        if expected.is_symlink() or actual != expected.resolve():
            raise ValueError("Contrast owner differs from requested checkout")
        pins[str(expected.relative_to(root))] = hashlib.sha256(
            actual.read_bytes()
        ).hexdigest()
    source = histories(root)
    represented = represented_comparison(root)
    point_screen = contrast_sample_source.bokesjon_membership(root)
    fixed = set(represented["cohorts"]["fixed_recent"]["grid_ids"])
    by_grid: dict[str, dict[tuple[int, int], dict[str, Any]]] = {}
    transitions, longer, turning = [], [], []
    for grid, values in source["histories"].items():
        ordered = _grid_rows(grid, values)
        lookup = {(row["younger_bp"], row["older_bp"]): row for row in ordered}
        by_grid[grid] = lookup
        is_fixed = all(lookup[window]["status"] == "eligible" for window in WINDOWS[:8])
        if is_fixed != (grid in fixed):
            raise ValueError(
                "Fixed recent grid cohort differs from represented comparison"
            )
        for metric in _METRICS:
            changes = contrast_calendar.adjacent_changes(ordered, metric)
            for index, change in enumerate(changes):
                transitions.append(
                    {
                        "grid_id": grid,
                        "latitude_degrees": ordered[0]["latitude"],
                        "fixed_recent": is_fixed,
                        "metric": metric,
                        "younger_status": ordered[index]["status"],
                        "older_status": ordered[index + 1]["status"],
                        **change,
                    }
                )
            turning.append(
                {
                    "grid_id": grid,
                    "latitude_degrees": ordered[0]["latitude"],
                    "fixed_recent": is_fixed,
                    "metric": metric,
                    **contrast_calendar.recent_turning(changes[:7]),
                }
            )
            for young, old in _LONGER:
                value = _paired_change(lookup[young], lookup[old], metric)
                longer.append(
                    {
                        "grid_id": grid,
                        "latitude_degrees": ordered[0]["latitude"],
                        "fixed_recent": is_fixed,
                        "metric": metric,
                        "younger_start_bp": young[0],
                        "younger_end_bp": young[1],
                        "older_start_bp": old[0],
                        "older_end_bp": old[1],
                        "younger_status": lookup[young]["status"],
                        "older_status": lookup[old]["status"],
                        "change_pp": value,
                    }
                )
    support_summaries = []
    for young, old in zip(WINDOWS, WINDOWS[1:], strict=False):
        for metric in _METRICS:
            for support, requested in (
                ("fixed_recent", fixed),
                ("available_pair", set(by_grid)),
            ):
                candidates = [
                    row
                    for row in transitions
                    if row["grid_id"] in requested
                    and row["metric"] == metric
                    and (row["younger_start_bp"], row["younger_end_bp"]) == young
                    and (row["older_start_bp"], row["older_end_bp"]) == old
                ]
                if len(candidates) != len(requested):
                    raise ValueError(
                        "Transition support does not cover the requested grids"
                    )
                available = [
                    row for row in candidates if row["direction"] != "unavailable"
                ]
                weights = {
                    row["grid_id"]: Fraction(cell_area_km2(row["latitude_degrees"]))
                    for row in available
                }
                denominator = sum(weights.values(), Fraction())
                numerator = sum(
                    (
                        weights[row["grid_id"]]
                        * (
                            Fraction(by_grid[row["grid_id"]][young][metric])
                            - Fraction(by_grid[row["grid_id"]][old][metric])
                        )
                        for row in available
                    ),
                    Fraction(),
                )
                support_summaries.append(
                    {
                        "support": support,
                        "metric": metric,
                        "younger_start_bp": young[0],
                        "younger_end_bp": young[1],
                        "older_start_bp": old[0],
                        "older_end_bp": old[1],
                        "requested_count": len(requested),
                        "eligible_count": len(available),
                        "unavailable_count": len(candidates) - len(available),
                        "increase_count": sum(
                            row["direction"] == "increase" for row in available
                        ),
                        "decrease_count": sum(
                            row["direction"] == "decrease" for row in available
                        ),
                        "tie_count": sum(
                            row["direction"] == "tie" for row in available
                        ),
                        "grid_ids": sorted(weights),
                        "weight_km2": float(denominator),
                        "change_pp": float(numerator / denominator)
                        if denominator
                        else None,
                    }
                )
    common = sorted(
        grid
        for grid, lookup in by_grid.items()
        if all(
            lookup[window]["status"] == "eligible"
            for window in {*_PRIMARY, *_PREINDUSTRIAL}
        )
    )
    common_rows = []
    for label, (young, old) in (
        ("recent", _PRIMARY),
        ("preindustrial", _PREINDUSTRIAL),
    ):
        for metric in _METRICS:
            weights = {
                grid: Fraction(cell_area_km2(by_grid[grid][young]["latitude"]))
                for grid in common
            }
            denominator = sum(weights.values(), Fraction())
            numerator = sum(
                (
                    weights[grid]
                    * (
                        Fraction(by_grid[grid][young][metric])
                        - Fraction(by_grid[grid][old][metric])
                    )
                    for grid in common
                ),
                Fraction(),
            )
            common_rows.append(
                {
                    "comparison": label,
                    "metric": metric,
                    "grid_ids": common,
                    "count": len(common),
                    "weight_km2": float(denominator),
                    "younger_start_bp": young[0],
                    "younger_end_bp": young[1],
                    "older_start_bp": old[0],
                    "older_end_bp": old[1],
                    "change_pp": float(numerator / denominator)
                    if denominator
                    else None,
                }
            )
    sample_inputs = {
        contrast_sample_source.REQUEST: contrast_sample_source.REQUEST_SHA256,
        contrast_sample_source.RAW: contrast_sample_source.RAW_SHA256,
    }
    for path, expected in {
        **source["source_identity"],
        **source["published_source_sha256"],
        **pins,
        **sample_inputs,
    }.items():
        if hashlib.sha256((root / path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Contrast input or owner changed during analysis: {path}")
    for name, expected in {
        **source["direct_owner_sha256"],
        **represented["direct_owner_sha256"],
    }.items():
        path = (
            root
            / "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/published_inventory/reading.py"
            if name == "published_inventory_reading"
            else directory / f"{name}.py"
        )
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Underlying source owner changed during analysis: {name}")
    return {
        "source_identity": source["source_identity"],
        "published_source_sha256": source["published_source_sha256"],
        "history_owner_sha256": source["direct_owner_sha256"],
        "represented_owner_sha256": represented["direct_owner_sha256"],
        "contrast_owner_sha256": pins,
        "scope": "Published modeled whole-cell source windows, not a Swedish land census or local reconstruction.",
        "preindustrial_rule": "Both native windows wholly older than 200 BP (1750 CE under BP1950); no interpolation.",
        "terminal_calendar": {
            "status": "unavailable",
            "reason": "Per-cell contributing samples and collection dates do not establish a common terminal-calendar window.",
        },
        "raw_0_100": {
            "status": "not_equated",
            "reason": "A bounded raw point-age screen does not establish the gridded youngest window's input membership.",
        },
        "transitions": transitions,
        "longer_contrasts": longer,
        "support_summaries": support_summaries,
        "turning_patterns": turning,
        "common_support_comparisons": common_rows,
        "bounded_point_screen": point_screen,
    }
