"""Exact finite-count discrimination under the fixed-background LOVE model."""

from collections.abc import Iterator
from dataclasses import dataclass
from fractions import Fraction
from math import isqrt, lcm

from bijux_pollenomics_lra.models.errors import ValidationError

from .homogeneous_counting import PROFILE, HomogeneousCountingSet
from .two_taxon_counting import _directed_float

_MAX_WORK_BITS = 250_000_000
_SQRT_SCALE = 10**24


@dataclass(frozen=True, slots=True)
class CoverResolution:
    """Exact optimal error and outward binomial affinity bounds."""

    total_count: int
    cover_alternatives: tuple[Fraction, Fraction]
    pollen_probabilities: tuple[Fraction, Fraction]
    minimum_equal_weight_error: Fraction
    affinity_bounds: tuple[float, float]
    affinity_error_lower_bound: float
    absolute_cover_error_lower_bound: Fraction


def _binomial_numerators(p: Fraction, total: int) -> Iterator[int]:
    """Yield count masses on the common denominator `p.denominator**total`."""
    left, right = p.numerator, p.denominator - p.numerator
    if not right:
        yield from (0 for _ in range(total))
        yield 1
        return
    weight = right**total
    for count in range(total):
        yield weight
        weight = weight * (total - count) * left // ((count + 1) * right)
    yield weight


def _sqrt_interval(value: Fraction) -> tuple[Fraction, Fraction]:
    lower = Fraction(
        isqrt(value.numerator * _SQRT_SCALE**2 // value.denominator), _SQRT_SCALE
    )
    return lower, lower if lower**2 == value else lower + Fraction(1, _SQRT_SCALE)


def exact_cover_resolution(
    counting: HomogeneousCountingSet, first: Fraction, second: Fraction
) -> CoverResolution:
    """Compare two exact first-taxon covers on one admitted counting context.

    Independent grains give ordered Bernoulli words. Within a count class
    each word has the same probability under either alternative, so summing
    their pointwise minima equals the overlap of the two count laws. At each
    observation any randomized decision incurs at least half that minimum
    mass, attained by choosing the more probable law. The result is the
    optimal equal-weight average error for either observation representation.

    The affinity of the count laws is the one-grain affinity raised to N
    by the binomial theorem. Nearest-alternative classification from a scalar
    cover estimate incurs at least half the cover separation on errors. Its
    equal-weight mean absolute loss is therefore bounded below by half the
    separation times the optimal classification error.
    """
    if any(
        type(value) is not Fraction or not 0 <= value <= 1 for value in (first, second)
    ):
        raise ValidationError("Cover alternatives must be exact fractions in [0, 1]")
    n = counting.total_count
    if (
        counting.profile != PROFILE
        or type(n) is not int
        or not 1 <= n <= 10_000
        or any(type(value) is not int or value < 0 for value in counting.counts)
        or sum(counting.counts) != n
    ):
        raise ValidationError("Expected an admitted fixed count total")
    a1, a2 = map(Fraction.from_float, counting.local_coefficients)
    b1, b2 = map(Fraction.from_float, counting.regional_deposition)
    if min(a1, a2) <= 0 or min(b1, b2) < 0:
        raise ValidationError(
            "Expected positive local response and nonnegative background"
        )

    def pollen(cover: Fraction) -> Fraction:
        local_first = a1 * cover
        return (local_first + b1) / (local_first + a2 * (1 - cover) + b1 + b2)

    p, q = pollen(first), pollen(second)
    # Bound the work before raising denominators or streaming the count masses.
    one_grain_denominator = lcm(p.denominator, q.denominator)
    if (n + 1) * n * one_grain_denominator.bit_length() > _MAX_WORK_BITS:
        raise ValidationError("Exact cover resolution count-law budget exceeded")
    multiplier_p = (one_grain_denominator // p.denominator) ** n
    multiplier_q = (one_grain_denominator // q.denominator) ** n
    overlap = sum(
        min(x * multiplier_p, y * multiplier_q)
        for x, y in zip(
            _binomial_numerators(p, n), _binomial_numerators(q, n), strict=True
        )
    )
    error = Fraction(overlap, 2 * one_grain_denominator**n)
    left = _sqrt_interval(p * q)
    right = _sqrt_interval((1 - p) * (1 - q))
    affinity_lower = (left[0] + right[0]) ** n
    affinity_upper = min(Fraction(1), left[1] + right[1]) ** n
    # Cauchy-Schwarz bounds TV by sqrt(1 - affinity**2).
    _, variation_upper = _sqrt_interval(1 - affinity_lower**2)
    return CoverResolution(
        n,
        (first, second),
        (p, q),
        error,
        (
            _directed_float(affinity_lower, upper=False),
            _directed_float(affinity_upper, upper=True),
        ),
        _directed_float((1 - variation_upper) / 2, upper=False),
        error * abs(first - second) / 2,
    )
