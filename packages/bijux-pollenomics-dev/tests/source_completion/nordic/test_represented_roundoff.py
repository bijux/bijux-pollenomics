"""Exact controls for observed baseline roundoff bounds."""

from fractions import Fraction
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.nordic.represented_roundoff import (
    observed_roundoff,
)


def prediction() -> dict[str, Any]:
    values = (0.1, 0.2, 0.3)
    return {
        "method": "training_mean",
        "taxon_axis": ["A"],
        "prediction_fractions": {"A": sum(values) / 3},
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
