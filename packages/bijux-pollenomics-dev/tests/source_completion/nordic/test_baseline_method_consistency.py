"""Check captured selection, tie, underflow and cross-method controls."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.nordic.baseline_method_consistency import (
    check_method_consistency,
)


def baseline_rows(distances: dict[str, float]) -> dict[str, dict[str, Any]]:
    nearest = min(distances.values())
    rows: dict[str, dict[str, Any]] = {}
    for method in ("training_mean", "nearest_site", "inverse_distance_squared"):
        selected = [
            group
            for group, distance in distances.items()
            if method == "training_mean"
            or (method == "inverse_distance_squared" and nearest != 0)
            or distance == nearest
        ]
        contributors = [
            {
                "group_id": group,
                "site_id": group,
                "distance_km": distances[group],
                "closed_composition": {"A": 1.0},
                "unnormalized_weight": (nearest / distances[group]) ** 2
                if method == "inverse_distance_squared" and nearest != 0
                else 1.0,
            }
            for group in selected
        ]
        rows[method] = {
            "method": method,
            "country": "DK",
            "target_site_id": "target",
            "bin_id": 0,
            "taxon_axis": ["A"],
            "prediction_fractions": {"A": 1.0},
            "training_group_ids": list(distances),
            "baseline_contributors": {
                "contributors": contributors,
                "weight_sum": sum(d["unnormalized_weight"] for d in contributors),
                "distance_used_in_prediction": method != "training_mean",
            },
        }
    return rows


@pytest.mark.parametrize(
    "distances",
    [
        {"a": 1.0, "b": 1.0, "c": 2.0},
        {"a": 0.0, "b": 0.0, "c": 2.0},
        {"a": 1e-150, "b": 1e150},
    ],
)
def test_captured_selection_handles_ties_zero_and_underflow(
    distances: dict[str, float],
) -> None:
    rows = baseline_rows(distances)
    before = deepcopy(rows)
    check_method_consistency(rows)
    assert rows == before


@pytest.mark.parametrize(
    "mutation",
    ["missing_nearest", "weight", "geometry", "roster", "target", "distance_flag"],
)
def test_changed_captured_method_choices_are_refused(mutation: str) -> None:
    rows = baseline_rows({"a": 1.0, "b": 1.0, "c": 2.0})
    if mutation == "missing_nearest":
        rows["nearest_site"]["baseline_contributors"]["contributors"].pop()
    elif mutation == "weight":
        rows["inverse_distance_squared"]["baseline_contributors"]["contributors"][2][
            "unnormalized_weight"
        ] = 0.5
    elif mutation == "geometry":
        rows["nearest_site"]["baseline_contributors"]["contributors"][0][
            "distance_km"
        ] = 3.0
    elif mutation == "roster":
        rows["training_mean"]["training_group_ids"].pop()
    elif mutation == "target":
        rows["nearest_site"]["target_site_id"] = "other"
    else:
        rows["training_mean"]["baseline_contributors"][
            "distance_used_in_prediction"
        ] = True
    with pytest.raises(ValueError):
        check_method_consistency(rows)
