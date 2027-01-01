"""Conditional inventory sensitivity for a constant-rate-of-supply model.

Inputs describe an explicitly admitted inventory family; they do not qualify
an activity measurement, a background estimate or the CRS model itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import isfinite, log1p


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


def _log_enclosure(ratio: Fraction, terms: int = 40) -> tuple[Fraction, Fraction]:
    """Enclose log(ratio) for ratio >= 1 by rational atanh series."""
    exponent = ratio.numerator.bit_length() - ratio.denominator.bit_length()
    scale = Fraction(2) ** exponent
    reduced = ratio / scale
    if reduced < 1:
        exponent -= 1
        reduced *= 2

    def series(value: Fraction) -> tuple[Fraction, Fraction]:
        z = (value - 1) / (value + 1)
        power = z
        total = Fraction(0)
        for index in range(terms):
            total += power / (2 * index + 1)
            power *= z * z
        tail = 2 * power / ((2 * terms + 1) * (1 - z * z))
        return 2 * total, 2 * total + tail

    low, high = series(reduced)
    two_low, two_high = series(Fraction(2))
    return low + exponent * two_low, high + exponent * two_high


def age_enclosure(inventory: Inventory, decay: Fraction) -> tuple[Fraction, Fraction]:
    """Return rational bounds enclosing the CRS age for one joint pair."""
    if (
        not isinstance(inventory, Inventory)
        or type(decay) is not Fraction
        or decay <= 0
    ):
        raise ValueError("An inventory pair and positive decay rate are required")
    lower, upper = _log_enclosure(inventory.initial / inventory.remaining)
    return lower / decay, upper / decay


def finite_age_bounds(
    pairs: tuple[Inventory, ...], decay: Fraction
) -> tuple[Fraction, Fraction]:
    """Return certified outer bounds over the supplied finite joint family."""
    if not pairs:
        raise ValueError("The joint inventory family must be nonempty")
    bounds = tuple(age_enclosure(pair, decay) for pair in pairs)
    return min(lower for lower, _ in bounds), max(upper for _, upper in bounds)


def finite_age_error_bound(
    reference: Inventory, alternatives: tuple[Inventory, ...], decay: Fraction
) -> Fraction:
    """Bound absolute age error over declared joint alternative pairs."""
    lower, upper = age_enclosure(reference, decay)
    if not alternatives:
        raise ValueError("The joint inventory family must be nonempty")
    return max(
        max(abs(other_lower - upper), abs(other_upper - lower))
        for other_lower, other_upper in (
            age_enclosure(pair, decay) for pair in alternatives
        )
    )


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


def sufficient_remaining_for_age_error(
    absolute_error: Fraction, decay: Fraction, tolerance: Fraction
) -> Fraction:
    """A conservative exact threshold for a fixed-initial age-error tolerance.

    For |error| <= d and I > d, the worst log error is
    log(I/(I-d))/decay. A zero inventory crossing is never admitted.
    """
    if any(
        type(v) is not Fraction or v <= 0 for v in (absolute_error, decay, tolerance)
    ):
        raise ValueError("Error, decay and tolerance must be positive rationals")
    product = decay * tolerance
    return absolute_error * (1 + product) / product
