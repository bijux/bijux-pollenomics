"""Error units and missing reference evidence cannot become accuracy claims."""

from fractions import Fraction
from typing import Any

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.acceptance_error import (
    candidate_account,
    compare_candidate,
)


def declaration(**changes: Any) -> dict[str, Any]:
    result = {
        "component": "cereals",
        "spatial_support": "same footprint",
        "temporal_support": "same period",
        "purpose": "prespecified validation",
        "predeclared": True,
        "reference_uncertainty_pp": 0,
    }
    result.update(changes)
    return result


def test_near_zero_units_cannot_be_conflated_or_certify_accuracy() -> None:
    account = candidate_account()
    absolute = account["near_zero_control"]["percentage_points"]
    relative = account["near_zero_control"]["relative_percent"]
    assert absolute["absolute_error_percentage_points"] == "1/100"
    assert relative["relative_error_percent"] == "100"
    assert absolute["point_comparison_within_limit"] is True
    assert relative["point_comparison_within_limit"] is False
    assert absolute["evaluation_status"] == relative["evaluation_status"] == "withheld"
    assert account["proposal"]["unit"] == "percentage_points_of_reconstructed_cover"
    assert all(
        row["total_scientific_error_interval"] is None for row in (absolute, relative)
    )


def test_zero_reference_is_undefined_even_for_zero_estimate() -> None:
    for estimate in (0, 1):
        result = compare_candidate(
            estimate, 0, convention="relative_percent", **declaration()
        )
        assert result["relative_error_percent"] is None
        assert result["point_comparison_within_limit"] is None
        assert result["evaluation_status"] == "withheld"


@pytest.mark.parametrize("convention", ["percentage_points", "relative_percent"])
def test_unavailable_reference_retains_unknown_errors_and_withholds_comparison(
    convention: Any,
) -> None:
    result = compare_candidate(42, None, convention=convention, **declaration())
    assert result["reference_percent"] is None
    assert result["absolute_error_percentage_points"] is None
    assert result["relative_error_percent"] is None
    assert result["conditional_error_bounds"] is None
    assert result["point_comparison_within_limit"] is None
    assert "reference_unavailable" in result["unresolved"]
    assert result["evaluation_status"] == "withheld"
    with pytest.raises(ValueError):
        compare_candidate(-1, None, convention=convention, **declaration())


def test_reference_interval_bounds_are_conditional_not_total_uncertainty() -> None:
    result = compare_candidate(
        42,
        40,
        convention="percentage_points",
        **declaration(reference_uncertainty_pp=3),
    )
    assert result["conditional_error_bounds"]["lower"] == "0"
    assert result["conditional_error_bounds"]["upper"] == "5"
    assert result["evaluation_status"] == "conditional_candidate_only"
    assert result["model_accuracy_established"] is False
    assert result["total_scientific_error_interval"] is None
    crossing_zero = compare_candidate(
        1, 1, convention="relative_percent", **declaration(reference_uncertainty_pp=1)
    )
    assert crossing_zero["conditional_error_bounds"] is None
    assert crossing_zero["evaluation_status"] == "withheld"


@pytest.mark.parametrize(
    "changes",
    [
        {"component": ""},
        {"predeclared": 1},
        {"reference_uncertainty_pp": -1},
        {"reference_uncertainty_pp": 101},
    ],
)
def test_missing_support_or_invalid_interval_is_refused(
    changes: dict[str, Any],
) -> None:
    with pytest.raises(ValueError):
        compare_candidate(
            1, 1, convention="percentage_points", **declaration(**changes)
        )


def test_binary_float_does_not_silently_define_an_exact_reference() -> None:
    with pytest.raises(ValueError, match="exact rational"):
        compare_candidate(
            0.1,  # type: ignore[arg-type]
            Fraction(1, 10),
            convention="percentage_points",
            **declaration(),
        )
