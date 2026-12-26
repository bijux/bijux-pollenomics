"""Keep proposed cover tolerances separate from measured model accuracy."""

from __future__ import annotations

from fractions import Fraction
from typing import Any, Literal

Convention = Literal["percentage_points", "relative_percent"]


def _number(value: Fraction | int) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (Fraction, int)):
        raise ValueError("An exact rational cover value is required")
    return Fraction(value)


def compare_candidate(
    estimate: Fraction | int,
    reference: Fraction | int | None,
    *,
    convention: Convention,
    limit: Fraction | int = 10,
    component: str,
    spatial_support: str,
    temporal_support: str,
    purpose: str,
    predeclared: bool,
    reference_uncertainty_pp: Fraction | int | None,
) -> dict[str, Any]:
    """Compare an explicit candidate rule without approving an accuracy claim.

    A supplied reference radius is a deterministic interval, not a confidence
    interval. It does not quantify the prediction's scientific uncertainty or
    authenticate the caller's support and prospective-declaration statements.
    """
    estimate, limit = map(_number, (estimate, limit))
    reference = _number(reference) if reference is not None else None
    if (
        not 0 <= estimate <= 100
        or reference is not None
        and not 0 <= reference <= 100
        or limit < 0
    ):
        raise ValueError("Cover must be in percent units and the limit nonnegative")
    if convention not in {"percentage_points", "relative_percent"}:
        raise ValueError("A supported error-unit convention is required")
    if type(predeclared) is not bool:
        raise ValueError("Prospective declaration must be explicit")
    support = {
        "component": component,
        "spatial_support": spatial_support,
        "temporal_support": temporal_support,
        "scientific_purpose": purpose,
    }
    if any(
        not isinstance(value, str) or not value.strip() for value in support.values()
    ):
        raise ValueError(
            "Component, matched support and scientific purpose are required"
        )
    absolute = abs(estimate - reference) if reference is not None else None
    relative = (
        absolute * 100 / reference if reference and absolute is not None else None
    )
    metric = absolute if convention == "percentage_points" else relative
    bounds = None
    uncertainty = None
    if reference_uncertainty_pp is not None:
        uncertainty = _number(reference_uncertainty_pp)
        if uncertainty < 0 or uncertainty > 100:
            raise ValueError("The declared reference interval leaves the cover domain")
        if reference is not None:
            low, high = reference - uncertainty, reference + uncertainty
            if low < 0 or high > 100:
                raise ValueError(
                    "The declared reference interval leaves the cover domain"
                )
            if convention == "percentage_points":
                ends = (abs(estimate - low), abs(estimate - high))
            elif low > 0:
                ends = (
                    abs(estimate - low) * 100 / low,
                    abs(estimate - high) * 100 / high,
                )
            else:
                ends = None
            if ends is not None:
                bounds = {
                    "lower": str(Fraction() if low <= estimate <= high else min(ends)),
                    "upper": str(max(ends)),
                    "scope": "declared_reference_interval_only_not_total_model_error",
                }
    unresolved = []
    if reference is None:
        unresolved.append("reference_unavailable")
    if not predeclared:
        unresolved.append("evaluation_rule_not_prospectively_fixed")
    if uncertainty is None:
        unresolved.append("reference_uncertainty_unquantified")
    if (
        reference is not None
        and convention == "relative_percent"
        and (metric is None or (uncertainty is not None and bounds is None))
    ):
        unresolved.append("relative_error_undefined_at_zero_reference_support")
    return {
        "estimate_percent": str(estimate),
        "reference_percent": str(reference) if reference is not None else None,
        "absolute_error_percentage_points": str(absolute)
        if absolute is not None
        else None,
        "relative_error_percent": str(relative) if relative is not None else None,
        "convention": convention,
        "candidate_limit": str(limit),
        "metric": "absolute_percentage_point_error"
        if convention == "percentage_points"
        else "relative_percent_error",
        "point_comparison_within_limit": metric <= limit
        if metric is not None
        else None,
        "reference_uncertainty_pp": str(uncertainty)
        if uncertainty is not None
        else None,
        "conditional_error_bounds": bounds,
        "support_declaration": support,
        "support_authentication": "caller_declared_not_independently_reviewed",
        "predeclared": predeclared,
        "unresolved": unresolved,
        "evaluation_status": "withheld" if unresolved else "conditional_candidate_only",
        "model_accuracy_established": False,
        "total_scientific_error_interval": None,
        "scientific_error_status": "unquantified_not_replaced_by_display_or_numerical_bounds",
    }


def candidate_account() -> dict[str, Any]:
    """Expose the clarified ten-point proposal and exact counterexamples."""
    common: dict[str, Any] = {
        "component": "cereal cover",
        "spatial_support": "synthetic matched footprint",
        "temporal_support": "synthetic matched period",
        "purpose": "explain a provisional error convention before model evaluation",
        "predeclared": False,
        "reference_uncertainty_pp": None,
    }
    conventions: tuple[Convention, ...] = ("percentage_points", "relative_percent")
    return {
        "schema": "swedish-candidate-cover-error.v1",
        "proposal": {
            "value": "10",
            "unit": "percentage_points_of_reconstructed_cover",
            "provenance": "retained user research clarification; provisional acceptance guidance, not measured accuracy",
            "adopted_evaluation_protocol": False,
            "pollen_loss_threshold": False,
        },
        "required_before_evaluation": [
            "prospectively_fixed_metric_and_rule",
            "named_component_and_scientific_purpose",
            "matched_location_period_categories_and_footprint",
            "qualified_reference_uncertainty_and_model_uncertainty_account",
            "reviewed_applicability_not_selected_after_viewing_performance",
        ],
        "near_zero_control": {
            convention: compare_candidate(
                Fraction(1, 50), Fraction(1, 100), convention=convention, **common
            )
            for convention in conventions
        },
        "zero_reference_control": compare_candidate(
            1, 0, convention="relative_percent", **common
        ),
        "unavailable_reference_control": compare_candidate(
            42, None, convention="percentage_points", **common
        ),
        "empirical_assessment": "not_performed_no_matched_reference_or_adopted_protocol_supplied",
    }
