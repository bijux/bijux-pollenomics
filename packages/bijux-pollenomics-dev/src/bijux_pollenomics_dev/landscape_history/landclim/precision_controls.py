"""Reconcile finite numerical controls without inventing a multi-source model."""

from __future__ import annotations

from collections.abc import Iterable
from fractions import Fraction
from math import fsum
from typing import Any

from .classification import GROUPS, TAXA, classify_means
from .partition_check import check_classification


def _left_to_right_binary_sum(values: Iterable[float]) -> float:
    """Preserve the declared uncorrected addition order across runtimes."""
    result = 0.0
    for value in values:
        result += value
    return result


def numerical_controls() -> dict[str, Any]:
    """Compare binary64 arithmetic with an independent exact-rational fixture.

    The signed three-term contrast is synthetic and has no empirical source
    interpretation. Its first and third terms share one baseline, so their
    cancellation is a declared dependence, not independent interval sampling.
    """
    fractions = (Fraction(1, 100), Fraction(1, 100 * 2**53), Fraction(-1, 100))
    exact = sum(fractions, Fraction()) * 100
    binary_terms = tuple(float(value) * 100 for value in fractions)
    input_oracle = sum(
        (Fraction.from_float(value) for value in binary_terms), Fraction()
    )
    naive, compensated = _left_to_right_binary_sum(binary_terms), fsum(binary_terms)
    margin = Fraction(1, 2**54)
    rounded_input = float(Fraction(1) + Fraction(1, 2**53))
    epsilon = 2.0**-44
    panel = dict.fromkeys(TAXA, 0.0)
    panel[TAXA[0]] = 100 - epsilon
    panel["Secale"] = epsilon
    panel.update(OL=epsilon, AL=epsilon)
    partition = classify_means(panel)
    check_classification(panel, GROUPS, partition)
    return {
        "schema": "swedish-precision-numerical-controls.v1",
        "three_term_contrast": {
            "source": "synthetic exact rational fixture; not empirical LandClim/OpenLand/KK10 inputs",
            "input_fraction_units": [str(value) for value in fractions],
            "conversion": "multiply each fraction by100 to obtain percentage points",
            "dependence": "first and third terms are one shared baseline with opposite signs",
            "exact_percentage_points": str(exact),
            "captured_binary_input_oracle": str(input_oracle),
            "input_conversion_error_pp": str(abs(input_oracle - exact)),
            "naive_result_pp": str(Fraction.from_float(naive)),
            "naive_actual_error_pp": str(abs(Fraction.from_float(naive) - exact)),
            "compensated_result_pp": str(Fraction.from_float(compensated)),
            "margin_pp": str(margin),
            "exact_above_margin": exact > margin,
            "naive_above_margin": Fraction.from_float(naive) > margin,
            "compensated_above_margin": Fraction.from_float(compensated) > margin,
        },
        "adjacent_rounding_control": {
            "exact_input": str(Fraction(1) + Fraction(1, 2**53)),
            "captured_binary_input": str(Fraction.from_float(rounded_input)),
            "exact_residual": str(Fraction(1, 2**53)),
            "binary_residual": str(Fraction.from_float(rounded_input - 1)),
            "interpretation": "binary rounding at the margin can erase a nonzero residual",
        },
        "operational_partition": {
            "source": "synthetic31-taxon composition, not an observed core",
            "producer": "classification.classify_means",
            "independent_checker": "partition_check.check_classification",
            "checker_passed": True,
            "cereal_share_non_tree_percent": partition["cereal_share_non_tree"],
            "scope": "exact-binary operational partition and percent-ratio check only",
        },
        "empirical_three_source_classification": {
            "status": "unavailable",
            "missing": [
                "admitted matched spatial temporal component support across three sources",
                "a justified common classifier and its dependency/error assumptions",
                "qualified uncertainty for all material scientific terms",
            ],
            "consequence": "synthetic controls and one-source partition checks do not certify an empirical three-source decision",
        },
        "probabilistic_error_or_field_accuracy_claim": False,
    }
