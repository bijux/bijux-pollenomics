"""Compute review-panel captions from retained matched source cohorts."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def _weighted_change(cells: list[dict[str, str]], metric: str) -> Decimal:
    weights = [Decimal(row["weight_km2"]) for row in cells]
    if not weights or any(not weight.is_finite() or weight <= 0 for weight in weights):
        raise ValueError("A nonempty positive represented-area cohort is required")
    changes = [
        Decimal(row[f"younger_{metric}_percent"])
        - Decimal(row[f"older_{metric}_percent"])
        for row in cells
    ]
    if any(not change.is_finite() for change in changes):
        raise ValueError("Nonfinite source values cannot support a caption")
    return sum(
        (weight * change for weight, change in zip(weights, changes, strict=True)),
        Decimal(0),
    ) / sum(weights, Decimal(0))


def captions(frames: dict[str, Any], cohort: str = "fixed_recent") -> dict[str, Any]:
    """Recompute fixed-cohort panel values from unrounded retained cell inputs."""
    if cohort not in {"fixed_recent", "both_high"}:
        raise ValueError("Unsupported review cohort")
    coverage = frames["holdout"]
    attempted = int(coverage["candidate_site_bins"])
    scored = int(coverage["predicted_site_bins"])
    refused = int(coverage["refused_training_support_site_bins"])
    if min(attempted, scored, refused) < 0 or scored + refused > attempted:
        raise ValueError("Holdout coverage does not reconcile")
    bands = []
    rows = frames["components"]
    totals = [
        row for row in rows if row["comparison"] == "full" and row["cohort"] == cohort
    ]
    boundaries = [(55, 58), (58, 61), (61, 64), (64, 67), (67, 70)]
    if {
        (int(row["south_latitude"]), int(row["north_latitude"])) for row in totals
    } != set(boundaries) or len(totals) != len(boundaries):
        raise ValueError("Fixed-recent latitude bands are incomplete or ambiguous")
    for south, north in boundaries:
        total = next(row for row in totals if int(row["south_latitude"]) == south)
        grid_ids = total["grid_ids"].split()
        if len(set(grid_ids)) != len(grid_ids):
            raise ValueError("Repeated grid in fixed-recent cohort")
        selected = [
            row
            for row in rows
            if row["comparison"] == "cell"
            and row["cohort"] == "fixed_recent"
            and row["grid_ids"] in grid_ids
        ]
        if len(selected) != len(grid_ids) or {
            row["grid_ids"] for row in selected
        } != set(grid_ids):
            raise ValueError("Fixed-recent source cell membership differs")
        result: dict[str, Any] = {
            "south_latitude": south,
            "north_latitude": north,
            "grid_ids": grid_ids,
            "grid_count": len(grid_ids),
            "status": total["status"],
            "open_land_change_pp": None,
            "cereal_change_pp": None,
        }
        if not grid_ids:
            if total["status"] != "unavailable" or any(
                total[f"{metric}_change_pp"] for metric in ("ol", "al")
            ):
                raise ValueError("An empty cohort cannot provide a modeled change")
        else:
            if total["status"] != "available":
                raise ValueError("A modeled cohort must be available")
            for metric, output in (
                ("ol", "open_land_change_pp"),
                ("al", "cereal_change_pp"),
            ):
                change = _weighted_change(selected, metric)
                if abs(change - Decimal(total[f"{metric}_change_pp"])) > Decimal(
                    "1e-11"
                ):
                    raise ValueError(
                        "Retained band caption disagrees with source cells"
                    )
                result[output] = str(change)
        bands.append(result)
    return {
        "holdout": {
            "site_count": coverage["sites"],
            "sample_count": coverage["selected_samples"],
            "attempted_site_bins": attempted,
            "scored_site_bins": scored,
            "refused_site_bins": refused,
            "unscored_site_bins": attempted - scored - refused,
        },
        "landscape": {
            "unit": "percentage points of modeled cover",
            "comparison": "0–100 BP minus 100–350 BP",
            "cohort": (
                "fixed recent, represented full spherical cell area"
                if cohort == "fixed_recent"
                else "both endpoint windows high quality, represented full spherical cell area"
            ),
            "bands": bands,
        },
    }
