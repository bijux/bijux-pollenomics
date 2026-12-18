"""Exact controls for observed baseline roundoff bounds."""

from fractions import Fraction
from typing import Any, Literal

import pytest

from bijux_pollenomics_dev.source_completion.nordic.represented_roundoff import (
    observed_roundoff,
)


def prediction() -> dict[str, Any]:
    values = (0.1, 0.2, 0.3)
    return {
        "method": "training_mean",
        "taxon_axis": ["A"],
        "prediction_fractions": {"A": ((0.0 + values[0]) + values[1] + values[2]) / 3},
        "training_group_ids": ["a", "b", "c"],
        "baseline_contributors": {
            "weight_sum": 3.0,
            "contributors": [
                {
                    "group_id": group,
                    "unnormalized_weight": 1.0,
                    "closed_composition": {"A": value},
                }
                for group, value in zip(("a", "b", "c"), values, strict=True)
            ],
        },
    }


def test_observed_bound_contains_independent_exact_error() -> None:
    row = prediction()
    exact_mean = sum((Fraction.from_float(v) for v in (0.1, 0.2, 0.3)), Fraction()) / 3
    exact_error = abs(
        Fraction.from_float(row["prediction_fractions"]["A"]) - exact_mean
    )
    result = observed_roundoff(row)["A"]
    assert result.actual_error == exact_error
    assert 0 < result.actual_error <= result.absolute_bound


def test_changed_saved_output_refuses_the_roundoff_account() -> None:
    row = prediction()
    row["prediction_fractions"]["A"] = 0.8
    with pytest.raises(ValueError, match="roundoff replay"):
        observed_roundoff(row)


def test_signed_zero_change_refuses_the_represented_trace() -> None:
    row = prediction()
    row["baseline_contributors"]["reduction_profile"] = "left-fold-binary64-v1"
    for donor in row["baseline_contributors"]["contributors"]:
        donor["closed_composition"]["A"] = 0.0
    row["prediction_fractions"]["A"] = 0.0
    assert observed_roundoff(row)["A"].actual_error == 0
    row["prediction_fractions"]["A"] = -0.0
    with pytest.raises(ValueError, match="roundoff replay"):
        observed_roundoff(row)


def test_unversioned_left_fold_reports_conditional_denominator() -> None:
    from bijux_pollenomics_dev.source_completion.nordic.represented_roundoff import (
        summarize_observed_roundoff,
    )

    row = prediction()
    row["baseline_contributors"]["weight_sum"] = 6.0
    row["prediction_fractions"]["A"] /= 2
    summary = summarize_observed_roundoff([row], Fraction(1))
    assert summary["unversioned_taxon_checks"] == 1
    assert "denominator_aware_taxon_checks" not in summary
    row["baseline_contributors"]["reduction_profile"] = "left-fold-binary64-v1"
    with pytest.raises(ValueError, match="denominator differs"):
        observed_roundoff(row)


def test_weighted_products_and_division_are_bounded() -> None:
    row = prediction()
    row["method"] = "inverse_distance_squared"
    row["training_group_ids"] = ["a", "b"]
    donors = row["baseline_contributors"]["contributors"][:2]
    donors[1]["unnormalized_weight"] = 0.25
    row["baseline_contributors"]["contributors"] = donors
    row["baseline_contributors"]["weight_sum"] = 1.25
    value = (0.1 * 1.0 + 0.2 * 0.25) / 1.25
    row["prediction_fractions"]["A"] = value
    exact = (
        Fraction.from_float(0.1) + Fraction.from_float(0.2) / 4
    ) / Fraction.from_float(1.25)
    result = observed_roundoff(row)["A"]
    assert result.actual_error == abs(Fraction.from_float(value) - exact)
    assert result.actual_error <= result.absolute_bound


def test_summary_refuses_vacuous_success_and_reports_excess_bound() -> None:
    from bijux_pollenomics_dev.source_completion.nordic.represented_roundoff import (
        summarize_observed_roundoff,
    )

    assert (
        summarize_observed_roundoff([], Fraction(0))["bound_within_tolerance"] is None
    )
    result = summarize_observed_roundoff([prediction()], Fraction(0))
    assert result["taxon_checks"] == 1
    assert result["bound_within_tolerance"] is False
    assert (
        summarize_observed_roundoff([prediction()], Fraction(1, 10**12))[
            "bound_within_tolerance"
        ]
        is True
    )


def test_nonfinite_intermediate_is_refused() -> None:
    row = prediction()
    row["training_group_ids"] = ["a", "b"]
    donors = row["baseline_contributors"]["contributors"][:2]
    for donor in donors:
        donor["unnormalized_weight"] = 1e308
        donor["closed_composition"]["A"] = 1.0
    row["baseline_contributors"]["contributors"] = donors
    row["baseline_contributors"]["weight_sum"] = 1e308
    with pytest.raises(ValueError, match="accumulation is not finite"):
        observed_roundoff(row)


@pytest.mark.parametrize("profile", ["runtime-python-sum-v1", "left-fold-binary64-v1"])
def test_profile_replays_actual_baseline_grid(
    profile: Literal["runtime-python-sum-v1", "left-fold-binary64-v1"],
) -> None:
    """Use the producer's selected ordered donors and binary64 output."""
    from itertools import product

    from bijux_pollenomics.analysis.lra_validation import Fold, predict_spatial_baseline

    fold = Fold("held-out", ("r:a", "r:b", "r:c"), ("r:z",), ("a", "b", "c"), ("z",))
    for values in product(range(1, 10), repeat=3):
        compositions = {
            group: {"A": number / 10, "B": 1 - number / 10}
            for group, number in reversed(
                list(zip(("a", "b", "c"), values, strict=True))
            )
        }
        for distances in (
            {"a": 1.0, "b": 1.0, "c": 1.0},
            {"a": 1.0, "b": 2.0, "c": 3.0},
        ):
            for method in ("training_mean", "nearest_site", "inverse_distance_squared"):
                result = predict_spatial_baseline(
                    fold,
                    compositions,
                    method=method,
                    input_ids=fold.train_record_ids,
                    dependency_graph=dict.fromkeys(fold.train_record_ids, ()),
                    distances_km=distances,
                    reduction_profile=profile,
                )
                weights = dict(result.selected_weights)
                selected = dict(result.selected_compositions)
                row = {
                    "method": method,
                    "taxon_axis": ["A", "B"],
                    "prediction_fractions": dict(result.fractions),
                    "training_group_ids": list(fold.train_group_ids),
                    "baseline_contributors": {
                        "weight_sum": result.weight_sum,
                        "reduction_profile": profile,
                        "contributors": [
                            {
                                "group_id": group,
                                "unnormalized_weight": weights[group],
                                "closed_composition": dict(selected[group]),
                            }
                            for group in result.selected_group_ids
                        ],
                    },
                }
                checked = observed_roundoff(row, profile=profile)
                assert all(
                    item.actual_error <= item.absolute_bound
                    for item in checked.values()
                )


def test_runtime_profile_refuses_reordered_donors() -> None:
    """Producer group order is part of the represented reduction input."""
    row = prediction()
    row["baseline_contributors"]["contributors"].reverse()
    with pytest.raises(ValueError, match="ordered donors"):
        observed_roundoff(row, profile="runtime-python-sum-v1")


def test_runtime_profile_replays_python_sum_and_refuses_changed_denominator() -> None:
    """A saved value must match the selected runtime and its ordered weights."""
    import math

    row = prediction()
    values = (0.1, 0.2, 0.3)
    runtime_value = sum(values) / 3
    legacy_value = ((0.0 + values[0]) + values[1] + values[2]) / 3
    row["prediction_fractions"]["A"] = runtime_value
    result = observed_roundoff(row, profile="runtime-python-sum-v1")["A"]
    assert result.actual_error <= result.absolute_bound
    if runtime_value != legacy_value:
        with pytest.raises(ValueError, match="roundoff replay"):
            observed_roundoff(row)
    row["baseline_contributors"]["weight_sum"] = math.nextafter(3.0, math.inf)
    with pytest.raises(ValueError, match="denominator differs"):
        observed_roundoff(row, profile="runtime-python-sum-v1")


def test_declared_left_fold_binds_order_denominator_and_output() -> None:
    """The declared deterministic profile admits only its recorded trace."""
    import math

    row = prediction()
    section = row["baseline_contributors"]
    section["reduction_profile"] = "left-fold-binary64-v1"
    measured = observed_roundoff(row)["A"]
    assert measured.actual_error <= measured.absolute_bound
    with pytest.raises(ValueError, match="profile differs"):
        observed_roundoff(row, profile="runtime-python-sum-v1")
    section["contributors"].reverse()
    with pytest.raises(ValueError, match="ordered donors"):
        observed_roundoff(row)
    section["contributors"].reverse()
    section["weight_sum"] = math.nextafter(3.0, math.inf)
    with pytest.raises(ValueError, match="denominator differs"):
        observed_roundoff(row)
    section["weight_sum"] = 3.0
    row["prediction_fractions"]["A"] = math.nextafter(
        row["prediction_fractions"]["A"], math.inf
    )
    with pytest.raises(ValueError, match="roundoff replay"):
        observed_roundoff(row)


def test_denominator_aware_bound_contains_exact_represented_weight_error() -> None:
    """Keep denominator formation distinct from the fixed-denominator bound."""
    from bijux_pollenomics_dev.source_completion.nordic.represented_roundoff import (
        summarize_observed_roundoff,
    )

    row = prediction()
    row["method"] = "inverse_distance_squared"
    section = row["baseline_contributors"]
    section["reduction_profile"] = "left-fold-binary64-v1"
    weights = (1.0, 0.1, 0.2)
    values = (0.1, 0.2, 0.3)
    for donor, weight in zip(section["contributors"], weights, strict=True):
        donor["unnormalized_weight"] = weight
    denominator = ((0.0 + weights[0]) + weights[1]) + weights[2]
    numerator = ((0.0 + values[0] * weights[0]) + values[1] * weights[1]) + values[
        2
    ] * weights[2]
    section["weight_sum"] = denominator
    row["prediction_fractions"]["A"] = numerator / denominator
    measured = observed_roundoff(row)["A"]
    exact_weights = sum(map(Fraction.from_float, weights), Fraction())
    exact_numerator = sum(
        (
            Fraction.from_float(v) * Fraction.from_float(w)
            for v, w in zip(values, weights, strict=True)
        ),
        Fraction(),
    )
    exact_error = abs(
        Fraction.from_float(numerator / denominator) - exact_numerator / exact_weights
    )
    assert (
        measured.denominator_formation_error
        == Fraction.from_float(denominator) - exact_weights
    )
    assert measured.denominator_formation_error != 0
    assert measured.denominator_effect is not None
    assert measured.denominator_aware_bound is not None
    assert exact_error <= measured.denominator_aware_bound
    summary = summarize_observed_roundoff([row], Fraction(1))
    assert summary["denominator_aware_taxon_checks"] == 1
    assert summary["maximum_denominator_aware_bound"] == str(
        measured.denominator_aware_bound
    )
    assert summary["maximum_denominator_formation_error"] == str(
        abs(measured.denominator_formation_error)
    )
