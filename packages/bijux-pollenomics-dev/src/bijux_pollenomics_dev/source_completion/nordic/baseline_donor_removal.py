"""Reconstruct one-donor counterfactuals from captured Nordic baseline inputs."""

from __future__ import annotations

from collections.abc import Iterator
from fractions import Fraction
from typing import Any

from .baseline_method_consistency import (
    captured_baseline_weights,
    check_method_consistency,
)
from .represented_mixture import BASELINE_METHODS


def _predict(
    donors: dict[str, dict[str, Any]], method: str, axis: list[str]
) -> tuple[dict[str, float], tuple[str, ...]]:
    """Reconstruct the declared baseline arithmetic from supplied captured values."""
    distances = {group: float(item["distance_km"]) for group, item in donors.items()}
    weights = captured_baseline_weights(distances, method)
    selected = tuple(weights)
    if method == "inverse_distance_squared" and min(distances.values()) != 0:
        denominator = sum(weights.values())
        return (
            {
                taxon: sum(
                    donors[group]["closed_composition"][taxon] * weights[group]
                    for group in selected
                )
                / denominator
                for taxon in axis
            },
            selected,
        )
    return (
        {
            taxon: sum(donors[group]["closed_composition"][taxon] for group in selected)
            / len(selected)
            for taxon in axis
        },
        selected,
    )


def donor_removal_counterfactuals(
    rows: dict[str, dict[str, Any]],
) -> Iterator[dict[str, object]]:
    """Yield one represented-input removal per donor and baseline method.

    This recomputes the declared baseline from captured values. It is not a
    native producer replay, causal effect, or independent source validation.
    Fewer than two remaining groups is the retained source writer's refusal.
    """
    check_method_consistency(rows)
    reference = rows["training_mean"]
    donors = {
        item["group_id"]: item
        for item in reference["baseline_contributors"]["contributors"]
    }
    axis = reference["taxon_axis"]
    for method in sorted(BASELINE_METHODS):
        original, selected = _predict(donors, method, axis)
        if original != rows[method]["prediction_fractions"]:
            raise ValueError("Captured baseline does not match reconstructed original")
        for group in sorted(donors):
            kept = {key: value for key, value in donors.items() if key != group}
            result: dict[str, object] = {
                "method": method,
                "removed_group_id": group,
                "selected_before": group in selected,
            }
            if len(kept) < 2:
                result.update(
                    {
                        "status": "refused",
                        "reason": "fewer_than_two_remaining_training_groups",
                    }
                )
            else:
                prediction, _ = _predict(kept, method, axis)
                largest = max(
                    abs(
                        Fraction.from_float(prediction[taxon])
                        - Fraction.from_float(original[taxon])
                    )
                    for taxon in axis
                )
                result.update(
                    {
                        "status": "computed",
                        "changed": largest != 0,
                        "max_absolute_fraction_change": str(largest),
                    }
                )
            yield result
