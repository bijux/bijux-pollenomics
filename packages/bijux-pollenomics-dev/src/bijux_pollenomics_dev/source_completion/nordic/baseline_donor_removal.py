"""Reconstruct one-donor counterfactuals from captured Nordic baseline inputs."""

from __future__ import annotations

from collections.abc import Iterator
from fractions import Fraction
from typing import Any

from bijux_pollenomics.analysis.lra_validation.baselines import left_fold_binary64

from .baseline_method_consistency import (
    captured_baseline_weights,
    check_method_consistency,
)
from .prediction_scope import NO_POSITIVE_DISTANCE
from .represented_mixture import BASELINE_METHODS


def _predict(
    donors: dict[str, dict[str, Any]],
    method: str,
    axis: list[str],
    profile: str = "runtime-python-sum-v1",
) -> tuple[dict[str, float], tuple[str, ...]]:
    """Reconstruct the declared baseline arithmetic from supplied captured values."""
    distances = {group: float(item["distance_km"]) for group, item in donors.items()}
    weights = captured_baseline_weights(distances, method)
    if profile not in {"runtime-python-sum-v1", "left-fold-binary64-v1"}:
        raise ValueError("Unsupported baseline reduction profile")
    reduce_values = left_fold_binary64 if profile == "left-fold-binary64-v1" else sum
    selected = tuple(weights)
    if method == "inverse_distance_squared" and min(distances.values()) != 0:
        denominator = reduce_values(weights.values())
        return (
            {
                taxon: reduce_values(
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
            taxon: reduce_values(
                donors[group]["closed_composition"][taxon] for group in selected
            )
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
    Apply the joint fold support rules before recomputing baseline arithmetic.
    """
    check_method_consistency(rows)
    reference = rows["training_mean"]
    donors = {
        item["group_id"]: item
        for item in reference["baseline_contributors"]["contributors"]
    }
    axis = reference["taxon_axis"]
    positive = {group for group, donor in donors.items() if donor["distance_km"] > 0}
    for method in sorted(BASELINE_METHODS):
        profile = rows[method]["baseline_contributors"].get(
            "reduction_profile", "runtime-python-sum-v1"
        )
        original, selected = _predict(donors, method, axis, profile)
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
            elif not positive or positive == {group}:
                result.update({"status": "refused", "reason": NO_POSITIVE_DISTANCE})
            else:
                prediction, _ = _predict(kept, method, axis, profile)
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
