"""Bound observed roundoff in captured baseline arithmetic with exact rationals."""

from dataclasses import dataclass
from fractions import Fraction
import math
from typing import Any

from .represented_mixture import mixture_requests, validate_tolerance


@dataclass(frozen=True, slots=True)
class ObservedRoundoff:
    """Exact represented-output error and an operation-wise absolute bound."""

    actual_error: Fraction
    absolute_bound: Fraction


def observed_roundoff(prediction: dict[str, Any]) -> dict[str, ObservedRoundoff]:
    """Bound one captured prediction using the replayed host operations.

    Product, addition and division errors are measured as exact differences
    between represented binary64 values and their rational operations. The
    captured output must match this replay. The bound is data- and runtime-
    specific; it is not an a priori IEEE error theorem or a source certificate.
    """
    mixture_requests(prediction, Fraction())
    section = prediction["baseline_contributors"]
    donors = section["contributors"]
    denominator = float(section["weight_sum"])
    exact_denominator = Fraction.from_float(denominator)
    result: dict[str, ObservedRoundoff] = {}
    for taxon in prediction["taxon_axis"]:
        total = 0.0
        exact_sum = Fraction()
        accumulated_error = Fraction()
        for donor in donors:
            value = float(donor["closed_composition"][taxon])
            weight = float(donor["unnormalized_weight"])
            exact_product = Fraction.from_float(value) * Fraction.from_float(weight)
            product = value * weight
            if not math.isfinite(product):
                raise ValueError("Roundoff replay product is not finite")
            accumulated_error += abs(Fraction.from_float(product) - exact_product)
            updated = total + product
            if not math.isfinite(updated):
                raise ValueError("Roundoff replay accumulation is not finite")
            accumulated_error += abs(
                Fraction.from_float(updated)
                - Fraction.from_float(total)
                - Fraction.from_float(product)
            )
            total = updated
            exact_sum += exact_product
        represented = total / denominator
        if not math.isfinite(represented):
            raise ValueError("Roundoff replay output is not finite")
        if represented != prediction["prediction_fractions"][taxon]:
            raise ValueError("Captured prediction differs from roundoff replay")
        division_error = abs(
            Fraction.from_float(represented)
            - Fraction.from_float(total) / exact_denominator
        )
        bound = accumulated_error / exact_denominator + division_error
        actual = abs(Fraction.from_float(represented) - exact_sum / exact_denominator)
        if actual > bound:
            raise AssertionError("Observed roundoff exceeds its exact bound")
        result[taxon] = ObservedRoundoff(actual, bound)
    return result


def summarize_observed_roundoff(
    predictions: list[dict[str, Any]], tolerance: Fraction
) -> dict[str, object]:
    """Summarize exact observed bounds without claiming success for an empty roster."""
    validate_tolerance(tolerance)
    count = 0
    maximum_error = Fraction()
    maximum_bound = Fraction()
    for row in predictions:
        for measurement in observed_roundoff(row).values():
            count += 1
            maximum_error = max(maximum_error, measurement.actual_error)
            maximum_bound = max(maximum_bound, measurement.absolute_bound)
    return {
        "taxon_checks": count,
        "maximum_error": str(maximum_error),
        "maximum_bound": str(maximum_bound),
        "bound_within_tolerance": maximum_bound <= tolerance if count else None,
    }
