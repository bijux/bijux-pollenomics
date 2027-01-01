"""Conditional ordering under a declared bivariate Gaussian chronology."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
from typing import Literal


@dataclass(frozen=True)
class GaussianOrder:
    """Probability of the first numeric date being strictly greater."""

    probability: float
    difference_variance: Fraction
    method: Literal["gaussian", "deterministic"]


def greater_date_probability(
    *,
    first_mean: Fraction,
    second_mean: Fraction,
    first_variance: Fraction,
    second_variance: Fraction,
    covariance: Fraction,
) -> GaussianOrder:
    """Evaluate P(first > second), refusing an invalid covariance or float range.

    The input axis must already have a declared time convention. Numerically
    greater does not itself mean earlier or later across different conventions.
    The nondegenerate probability uses the platform floating-point erfc and is
    not an outward-rounded probability certificate.
    """
    values = (first_mean, second_mean, first_variance, second_variance, covariance)
    if any(type(value) is not Fraction for value in values):
        raise ValueError("Gaussian parameters must be exact fractions")
    if (
        first_variance < 0
        or second_variance < 0
        or covariance**2 > first_variance * second_variance
    ):
        raise ValueError("Gaussian covariance must be positive semidefinite")
    delta = first_mean - second_mean
    variance = first_variance + second_variance - 2 * covariance
    if variance == 0:
        return GaussianOrder(float(delta > 0), variance, "deterministic")
    try:
        numeric_delta = float(delta)
        numeric_variance = float(variance)
    except OverflowError as error:
        raise ValueError(
            "Gaussian calculation is outside the supported float range"
        ) from error
    if (
        not math.isfinite(numeric_delta)
        or not math.isfinite(numeric_variance)
        or numeric_variance <= 0
        or (delta != 0 and numeric_delta == 0)
    ):
        raise ValueError("Gaussian calculation is outside the supported float range")
    z = numeric_delta / math.sqrt(numeric_variance)
    if not math.isfinite(z) or (delta != 0 and z == 0):
        raise ValueError("Gaussian calculation is outside the supported float range")
    probability = 0.5 * math.erfc(-z / math.sqrt(2.0))
    if probability in (0.0, 1.0) or (delta != 0 and probability == 0.5):
        raise ValueError("Gaussian probability is outside the supported float range")
    return GaussianOrder(probability, variance, "gaussian")
