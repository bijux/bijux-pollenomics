"""Compare captured Nordic baseline choices against their shared donor roster."""

from __future__ import annotations

from fractions import Fraction
import math
from typing import Any

from .represented_mixture import (
    BASELINE_METHODS,
    mixture_requests,
    require_closed_vector,
)


def captured_baseline_weights(
    distances: dict[str, float], method: str
) -> dict[str, float]:
    """Select donors and represented weights for an admitted baseline distance roster."""
    if (
        method not in BASELINE_METHODS
        or not distances
        or any(not math.isfinite(value) or value < 0 for value in distances.values())
    ):
        raise ValueError("Baseline method or distance roster differs")
    nearest = min(distances.values())
    selected = [
        group
        for group in sorted(distances)
        if method == "training_mean"
        or (method == "inverse_distance_squared" and nearest != 0)
        or distances[group] == nearest
    ]
    return {
        group: (nearest / distances[group]) ** 2
        if method == "inverse_distance_squared" and nearest != 0
        else 1.0
        for group in selected
    }


def check_method_consistency(rows: dict[str, dict[str, Any]]) -> None:
    """Check recorded method selection and represented weights for one target.

    The mean row supplies the captured full donor roster and distances. This
    cross-method check does not authenticate that roster, its coordinates or
    the producer, and does not prove any ecological interpretation.
    """
    if set(rows) != set(BASELINE_METHODS):
        raise ValueError("Baseline method roster differs")
    for method, row in rows.items():
        if row.get("method") != method:
            raise ValueError("Baseline method identity differs")
        mixture_requests(row, Fraction())
        axis = tuple(row["taxon_axis"])
        require_closed_vector(row["prediction_fractions"], axis)
        for donor in row["baseline_contributors"]["contributors"]:
            require_closed_vector(donor["closed_composition"], axis)
    mean = rows["training_mean"]
    if (
        not isinstance(mean.get("country"), str)
        or not mean["country"]
        or not isinstance(mean.get("target_site_id"), str)
        or not mean["target_site_id"]
        or type(mean.get("bin_id")) is not int
        or mean["bin_id"] < 0
    ):
        raise ValueError("Baseline target identity differs")
    for row in rows.values():
        if any(
            row.get(field) != mean.get(field)
            for field in ("country", "target_site_id", "bin_id", "taxon_axis")
        ):
            raise ValueError("Baseline target or taxon identity differs")
    reference = mean["baseline_contributors"]["contributors"]
    donors = {item["group_id"]: item for item in reference}
    if set(donors) != set(mean["training_group_ids"]):
        raise ValueError("Baseline mean donor roster differs")
    distances: dict[str, float] = {}
    for group, item in donors.items():
        distance, site = item.get("distance_km"), item.get("site_id")
        if type(distance) not in (int, float) or not isinstance(site, str) or not site:
            raise ValueError("Baseline captured donor geometry differs")
        try:
            number = float(distance)
        except OverflowError as error:
            raise ValueError("Baseline captured donor geometry differs") from error
        if (
            not math.isfinite(number)
            or number < 0
            or (type(distance) is int and int(number) != distance)
        ):
            raise ValueError("Baseline captured donor geometry differs")
        distances[group] = number
    for method, row in rows.items():
        section = row["baseline_contributors"]
        if section.get("distance_used_in_prediction") is not (
            method != "training_mean"
        ):
            raise ValueError("Baseline distance-use flag differs")
        if set(row["training_group_ids"]) != set(donors):
            raise ValueError("Baseline training roster differs")
        observed = {item["group_id"]: item for item in section["contributors"]}
        weights = captured_baseline_weights(distances, method)
        if set(observed) != set(weights):
            raise ValueError("Baseline selected donor roster differs")
        for group, item in observed.items():
            expected = donors[group]
            if any(
                item.get(field) != expected.get(field)
                for field in ("site_id", "distance_km", "closed_composition")
            ):
                raise ValueError("Baseline captured donor values differ")
            if (
                type(item.get("unnormalized_weight")) not in (int, float)
                or item["unnormalized_weight"] != weights[group]
            ):
                raise ValueError("Baseline represented weight differs")
