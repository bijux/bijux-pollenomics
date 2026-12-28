"""Controls for reconstructed baseline donor-removal scenarios."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.nordic.baseline_donor_removal import (
    donor_removal_counterfactuals,
)
from bijux_pollenomics_dev.source_completion.nordic.prediction_scope import (
    NO_POSITIVE_DISTANCE,
)


def captured() -> dict[str, dict[str, Any]]:
    composition = {
        "a": {"A": 1.0, "B": 0.0},
        "b": {"A": 0.0, "B": 1.0},
        "c": {"A": 1.0, "B": 0.0},
    }
    distances = {"a": 1.0, "b": 1.0, "c": 2.0}
    rows = {}
    for method, selected, weights, prediction in (
        ("training_mean", ("a", "b", "c"), (1.0, 1.0, 1.0), {"A": 2 / 3, "B": 1 / 3}),
        ("nearest_site", ("a", "b"), (1.0, 1.0), {"A": 0.5, "B": 0.5}),
        (
            "inverse_distance_squared",
            ("a", "b", "c"),
            (1.0, 1.0, 0.25),
            {"A": 1.25 / 2.25, "B": 1 / 2.25},
        ),
    ):
        donors = [
            {
                "group_id": group,
                "site_id": group,
                "distance_km": distances[group],
                "closed_composition": composition[group],
                "unnormalized_weight": weight,
            }
            for group, weight in zip(selected, weights, strict=True)
        ]
        rows[method] = {
            "method": method,
            "country": "DK",
            "target_site_id": "target",
            "bin_id": 0,
            "taxon_axis": ["A", "B"],
            "prediction_fractions": prediction,
            "training_group_ids": list(distances),
            "baseline_contributors": {
                "contributors": donors,
                "weight_sum": sum(weights),
                "distance_used_in_prediction": method != "training_mean",
            },
        }
    return rows


def test_selected_and_unused_donor_removals_have_distinct_effects() -> None:
    rows = captured()
    before = deepcopy(rows)
    outcomes = {
        (r["method"], r["removed_group_id"]): r
        for r in donor_removal_counterfactuals(rows)
    }
    assert rows == before
    assert len(outcomes) == 9
    assert outcomes["nearest_site", "a"]["selected_before"] is True
    assert outcomes["nearest_site", "a"]["changed"] is True
    assert outcomes["nearest_site", "c"]["selected_before"] is False
    assert outcomes["nearest_site", "c"]["changed"] is False
    assert outcomes["inverse_distance_squared", "c"]["changed"] is True


def test_changed_recorded_prediction_is_refused() -> None:
    rows = captured()
    rows["nearest_site"]["prediction_fractions"] = {"A": 0.6, "B": 0.4}
    with pytest.raises(ValueError, match="reconstructed original"):
        list(donor_removal_counterfactuals(rows))


def test_two_group_removals_preserve_source_refusal() -> None:
    rows = captured()
    for row in rows.values():
        row["training_group_ids"] = ["a", "b"]
        row["prediction_fractions"] = {"A": 0.5, "B": 0.5}
        row["baseline_contributors"]["contributors"] = [
            item
            for item in row["baseline_contributors"]["contributors"]
            if item["group_id"] != "c"
        ]
        row["baseline_contributors"]["weight_sum"] = 2.0
    outcomes = list(donor_removal_counterfactuals(rows))
    assert len(outcomes) == 6
    assert all(row["status"] == "refused" for row in outcomes)
    assert all(
        row["reason"] == "fewer_than_two_remaining_training_groups" for row in outcomes
    )


def test_removing_the_only_remote_donor_refuses_the_joint_fold() -> None:
    rows = captured()
    for row in rows.values():
        for donor in row["baseline_contributors"]["contributors"]:
            if donor["group_id"] in {"a", "b"}:
                donor["distance_km"] = 0.0
    rows["inverse_distance_squared"] = {
        **deepcopy(rows["nearest_site"]),
        "method": "inverse_distance_squared",
    }
    outcomes = {
        (row["method"], row["removed_group_id"]): row
        for row in donor_removal_counterfactuals(rows)
    }
    for method in rows:
        removed_remote = outcomes[(method, "c")]
        assert removed_remote["selected_before"] is (method == "training_mean")
        assert removed_remote["status"] == "refused"
        assert removed_remote["reason"] == NO_POSITIVE_DISTANCE
        assert "changed" not in removed_remote
    for method in ("nearest_site", "inverse_distance_squared"):
        removed_local = outcomes[(method, "a")]
        assert removed_local["selected_before"] is True
        assert removed_local["changed"] is True


def test_selected_zero_weight_donor_can_have_no_effect() -> None:
    rows = captured()
    for row in rows.values():
        for donor in row["baseline_contributors"]["contributors"]:
            donor["distance_km"] = 1e150 if donor["group_id"] == "c" else 1e-150
    weighted = rows["inverse_distance_squared"]
    weighted["baseline_contributors"]["contributors"][2]["unnormalized_weight"] = 0.0
    weighted["baseline_contributors"]["weight_sum"] = 2.0
    weighted["prediction_fractions"] = {"A": 0.5, "B": 0.5}
    outcomes = {
        (r["method"], r["removed_group_id"]): r
        for r in donor_removal_counterfactuals(rows)
    }
    result = outcomes["inverse_distance_squared", "c"]
    assert result["selected_before"] is True
    assert result["changed"] is False
