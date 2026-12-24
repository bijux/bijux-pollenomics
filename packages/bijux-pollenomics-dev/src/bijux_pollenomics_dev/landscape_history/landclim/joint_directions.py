"""Paired OL and AL direction diagnostics on declared modeled-cell support."""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from math import fsum, isfinite
from typing import Any


def sign(value: float, *, tolerance: float = 0.0) -> str:
    """Distinguish exact ties from direction below an explicit sensitivity threshold."""
    if not isfinite(value) or not isfinite(tolerance) or tolerance < 0:
        raise ValueError("finite value and nonnegative tolerance required")
    if value == 0:
        return "tie"
    if abs(value) <= tolerance:
        return "ambiguous"
    return "increase" if value > 0 else "decrease"


def weighted_quantile(
    values: list[tuple[float, float]], probability: Fraction
) -> float:
    """Use the inverse weighted empirical distribution, averaging an exact boundary."""
    if not values or not 0 <= probability <= 1:
        raise ValueError("nonempty weighted distribution and unit probability required")
    if any(not isfinite(value) or not isfinite(weight) for value, weight in values):
        raise ValueError("finite values and weights required")
    ordered = sorted(
        (Fraction.from_float(v), Fraction.from_float(w)) for v, w in values
    )
    if any(weight <= 0 for _, weight in ordered):
        raise ValueError("positive finite weights required")
    target = sum((weight for _, weight in ordered), Fraction()) * probability
    cumulative = Fraction()
    for index, (value, weight) in enumerate(ordered):
        cumulative += weight
        if cumulative > target or index == len(ordered) - 1:
            return float(value)
        if cumulative == target:
            return float((value + ordered[index + 1][0]) / 2)
    raise AssertionError("unreachable quantile")


def clusters(
    rows: list[dict[str, Any]], *, corners: bool, concordant: bool = False
) -> dict[str, list[str]]:
    """Connect observed cells in one sign relationship; ties cannot be bridges."""
    remaining = {
        str(row["grid_id"]): row
        for row in rows
        if (
            row["ol_sign"] == row["al_sign"]
            and row["ol_sign"] in {"increase", "decrease"}
            if concordant
            else {row["ol_sign"], row["al_sign"]} == {"increase", "decrease"}
        )
    }
    groups: list[list[str]] = []
    while remaining:
        seed = min(remaining)
        pending = [remaining.pop(seed)]
        group = [seed]
        while pending:
            current = pending.pop()
            for key, other in list(remaining.items()):
                dx = abs(current["longitude"] - other["longitude"])
                dy = abs(current["latitude"] - other["latitude"])
                if max(dx, dy) == 1 and (corners or dx + dy == 1):
                    pending.append(remaining.pop(key))
                    group.append(key)
        groups.append(sorted(group))
    return {str(index + 1): group for index, group in enumerate(groups)}


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Describe matched whole-cell changes without inferring Swedish land area."""
    if not rows or len({row["grid_id"] for row in rows}) != len(rows):
        raise ValueError("unique nonempty paired-cell roster required")
    table: dict[str, list[str]] = defaultdict(list)
    total_weight = fsum(float(row["weight_km2"]) for row in rows)
    metrics: dict[str, Any] = {}
    bands: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        table[f"{row['ol_sign']}/{row['al_sign']}"].append(row["grid_id"])
        band = min(int((row["latitude"] - 55) // 3), 4)
        bands[f"{55 + 3 * band}–{58 + 3 * band}°N"].append(row)
    for metric in ("ol_change", "al_change", "remainder_change"):
        weighted = [(float(row[metric]), float(row["weight_km2"])) for row in rows]
        metrics[metric] = {
            "mean_pp": fsum(value * weight for value, weight in weighted)
            / total_weight,
            "q25_pp": weighted_quantile(weighted, Fraction(1, 4)),
            "median_pp": weighted_quantile(weighted, Fraction(1, 2)),
            "q75_pp": weighted_quantile(weighted, Fraction(3, 4)),
        }
    band_means = {
        band: {
            metric: fsum(row[metric] * row["weight_km2"] for row in members)
            / fsum(row["weight_km2"] for row in members)
            for metric in ("ol_change", "al_change")
        }
        for band, members in sorted(bands.items())
    }
    band_sign_members = {
        f"{55 + 3 * index}–{58 + 3 * index}°N": {
            f"{ol}/{al}": sorted(
                row["grid_id"]
                for row in bands.get(f"{55 + 3 * index}–{58 + 3 * index}°N", [])
                if row["ol_sign"] == ol and row["al_sign"] == al
            )
            for ol in ("decrease", "tie", "increase")
            for al in ("decrease", "tie", "increase")
        }
        for index in range(5)
    }
    return {
        "count": len(rows),
        "whole_cell_area_km2": total_weight,
        "uncertainty_qualified_joint_members": {
            "unresolved/unresolved": sorted(row["grid_id"] for row in rows)
        },
        "uncertainty_qualified_margins": {
            "ol": {"unresolved": len(rows)},
            "al": {"unresolved": len(rows)},
        },
        "joint_sign_members": {
            f"{ol}/{al}": sorted(table[f"{ol}/{al}"])
            for ol in ("decrease", "tie", "increase")
            for al in ("decrease", "tie", "increase")
        },
        "joint_sign_area_km2": {
            f"{ol}/{al}": fsum(
                row["weight_km2"]
                for row in rows
                if row["ol_sign"] == ol and row["al_sign"] == al
            )
            for ol in ("decrease", "tie", "increase")
            for al in ("decrease", "tie", "increase")
        },
        "metrics": metrics,
        "band_mean_pp": band_means,
        "band_joint_sign_members": band_sign_members,
        "band_joint_sign_area_km2": {
            band: {
                pair: fsum(
                    row["weight_km2"]
                    for row in bands.get(band, [])
                    if row["grid_id"] in ids
                )
                for pair, ids in cells.items()
            }
            for band, cells in band_sign_members.items()
        },
        "band_opposes_overall": {
            metric: [
                band
                for band, means in band_means.items()
                if means[metric] * metrics[metric]["mean_pp"] < 0
            ]
            for metric in ("ol_change", "al_change")
        },
        "edge_discordance_clusters": clusters(rows, corners=False),
        "corner_discordance_clusters": clusters(rows, corners=True),
        "edge_concordance_clusters": clusters(rows, corners=False, concordant=True),
        "corner_concordance_clusters": clusters(rows, corners=True, concordant=True),
    }
