"""Conditional inventory sensitivity for a constant-rate-of-supply model.

Inputs describe an explicitly admitted inventory family; they do not qualify
an activity measurement, a background estimate or the CRS model itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import expm1, isfinite, log1p


@dataclass(frozen=True, slots=True)
class Inventory:
    """Positive joint initial and remaining unsupported inventories."""

    initial: Fraction
    remaining: Fraction

    def __post_init__(self) -> None:
        if (
            type(self.initial) is not Fraction
            or type(self.remaining) is not Fraction
            or not 0 < self.remaining <= self.initial
        ):
            raise ValueError("Inventories require 0 < remaining <= initial")


def inventory_age(inventory: Inventory, decay: Fraction) -> float:
    """Return CRS age in inverse-decay time units for one admissible pair."""
    if (
        not isinstance(inventory, Inventory)
        or type(decay) is not Fraction
        or decay <= 0
    ):
        raise ValueError("An inventory pair and positive decay rate are required")
    try:
        age = log1p(
            float((inventory.initial - inventory.remaining) / inventory.remaining)
        ) / float(decay)
    except (OverflowError, ZeroDivisionError) as exc:
        raise ValueError("Age is outside numerical range") from exc
    if not isfinite(age) or (inventory.initial != inventory.remaining and age == 0):
        raise ValueError("Age is outside numerical range")
    return age


def finite_age_bounds(
    pairs: tuple[Inventory, ...], decay: Fraction
) -> tuple[float, float]:
    """Return attaining extrema over the supplied finite *joint* family."""
    if not pairs:
        raise ValueError("The joint inventory family must be nonempty")
    ages = tuple(inventory_age(pair, decay) for pair in pairs)
    return min(ages), max(ages)


def unsupported_variance(
    total_variance: Fraction, supported_variance: Fraction, covariance: Fraction
) -> Fraction:
    """Return Var(T-S) after checking a valid two-variable covariance matrix."""
    if any(
        type(v) is not Fraction
        for v in (total_variance, supported_variance, covariance)
    ):
        raise ValueError("Variance inputs must be exact rationals")
    if (
        total_variance < 0
        or supported_variance < 0
        or covariance * covariance > total_variance * supported_variance
    ):
        raise ValueError("Measurement covariance must be positive semidefinite")
    return total_variance + supported_variance - 2 * covariance


def unsupported_support(
    total: tuple[Fraction, Fraction], supported: tuple[Fraction, Fraction]
) -> tuple[Fraction, Fraction]:
    """Return the exact difference range for the declared rectangular family.

    A negative lower endpoint records noisy or incompatible states. It is not
    silently clipped or admitted as physical unsupported activity.
    """
    if (
        len(total) != 2
        or len(supported) != 2
        or any(type(v) is not Fraction for v in (*total, *supported))
        or total[0] > total[1]
        or supported[0] > supported[1]
    ):
        raise ValueError("Measurement ranges must be ordered exact pairs")
    return total[0] - supported[1], total[1] - supported[0]


def physically_admissible_unsupported(
    total: tuple[Fraction, Fraction], supported: tuple[Fraction, Fraction]
) -> tuple[Fraction, Fraction] | None:
    """Intersect raw difference support with nonnegative physical activity.

    This is a separate conditional region, not a replacement for the raw
    measurement range or a claim that a noisy negative value was zero.
    """
    unsupported_support(total, supported)  # validate the declared raw ranges
    if total[1] < 0 or supported[1] < 0:
        return None
    lower = max(Fraction(0), total[0]) - supported[1]
    upper = total[1] - max(Fraction(0), supported[0])
    if upper < 0:
        return None
    return max(Fraction(0), lower), upper


def minimum_remaining_for_age_error(
    absolute_error: Fraction, decay: Fraction, tolerance: Fraction
) -> float:
    """Minimum inventory for a fixed-initial-inventory age-error tolerance.

    For |error| <= d and I > d, the worst log error is
    log(I/(I-d))/decay. A zero inventory crossing is never admitted.
    """
    if any(
        type(v) is not Fraction or v <= 0 for v in (absolute_error, decay, tolerance)
    ):
        raise ValueError("Error, decay and tolerance must be positive rationals")
    try:
        denominator = -expm1(-float(decay * tolerance))
        threshold = float(absolute_error) / denominator
    except (OverflowError, ZeroDivisionError) as exc:
        raise ValueError("Threshold is outside numerical range") from exc
    if not isfinite(threshold) or threshold <= float(absolute_error):
        raise ValueError("Threshold is outside numerical range")
    return threshold
