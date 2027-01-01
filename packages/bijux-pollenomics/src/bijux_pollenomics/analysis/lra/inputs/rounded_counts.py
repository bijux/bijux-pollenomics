"""Exact count witnesses for declared rounded pollen percentages.

The supported convention is decimal percentage rounding to nearest with ties
away from zero. Values and counts are evidence supplied by the caller; an
inferred feasible witness is not an observed count or a sampling law.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import product
import math


@dataclass(frozen=True)
class CountWitness:
    """One integer composition consistent with the declared rounded values."""

    total: int
    counts: tuple[int, ...]


def _check_report(reported: tuple[Fraction, ...], decimals: int) -> Fraction:
    if type(decimals) is not int or not 0 <= decimals <= 6:
        raise ValueError("decimal places must be an integer between 0 and 6")
    if not reported or any(
        type(value) is not Fraction or not 0 <= value <= 100 for value in reported
    ):
        raise ValueError("reported percentages must be exact values between 0 and 100")
    quantum = Fraction(1, 10**decimals)
    if any((value / quantum).denominator != 1 for value in reported):
        raise ValueError("reported percentage is not on the declared rounding grid")
    return quantum


def _ceil(value: Fraction) -> int:
    return -((-value.numerator) // value.denominator)


def _count_bounds(value: Fraction, quantum: Fraction, total: int) -> range:
    lower = max(0, _ceil((value - quantum / 2) * total / 100))
    upper = min(total, _ceil((value + quantum / 2) * total / 100) - 1)
    return range(lower, upper + 1)


def enumerate_count_witnesses(
    reported: tuple[Fraction, ...],
    *,
    decimals: int,
    minimum_total: int,
    maximum_total: int | None,
) -> tuple[CountWitness, ...]:
    """Enumerate all witnesses on a declared finite total range.

    A missing upper total is refused: a finite scan must not be reported as the
    complete set of possible sample sizes. Resource limits fail rather than
    returning a silently truncated population.
    """
    quantum = _check_report(reported, decimals)
    if (
        type(minimum_total) is not int
        or type(maximum_total) is not int
        or minimum_total < 1
        or maximum_total < minimum_total
        or maximum_total > 10_000
    ):
        raise ValueError("a finite ordered total range between 1 and 10000 is required")
    results = []
    for total in range(minimum_total, maximum_total + 1):
        ranges = tuple(_count_bounds(value, quantum, total) for value in reported)
        if math.prod(len(options) for options in ranges) > 100_000:
            raise ValueError(
                "candidate count combinations exceed the enumeration limit"
            )
        for counts in product(*ranges):
            if sum(counts) == total:
                results.append(CountWitness(total, counts))
                if len(results) > 100_000:
                    raise ValueError("count witnesses exceed the enumeration limit")
    return tuple(results)


def verify_scalable_witness(
    reported: tuple[Fraction, ...], *, decimals: int, counts: tuple[int, ...]
) -> CountWitness:
    """Check a witness whose positive integer multiples give unbounded totals."""
    quantum = _check_report(reported, decimals)
    if len(counts) != len(reported) or any(
        type(count) is not int or count < 0 for count in counts
    ):
        raise ValueError("counts must be nonnegative integers on the reported axis")
    total = sum(counts)
    if total == 0 or any(
        count not in _count_bounds(value, quantum, total)
        for value, count in zip(reported, counts, strict=True)
    ):
        raise ValueError("counts do not witness the reported percentages")
    return CountWitness(total, counts)


def construct_unbounded_witness(
    reported: tuple[Fraction, ...], *, decimals: int
) -> CountWitness | None:
    """Construct a feasible rational composition, or certify it impossible.

    Each rounding bin has an inclusive lower endpoint and an upper endpoint
    that is exclusive unless clipped at 100. Their intersection with the
    simplex is nonempty exactly when the endpoint sums admit 100 under those
    inclusion rules. A rational point in it scales to unbounded integer totals.
    """
    quantum = _check_report(reported, decimals)
    lower = tuple(max(Fraction(0), value - quantum / 2) for value in reported)
    upper = tuple(min(Fraction(100), value + quantum / 2) for value in reported)
    lower_sum, upper_sum = sum(lower, Fraction(0)), sum(upper, Fraction(0))
    if lower_sum > 100 or upper_sum < 100:
        return None
    if upper_sum == 100 and any(value + quantum / 2 <= 100 for value in reported):
        return None
    if upper_sum == lower_sum:
        fraction = Fraction(0)
    else:
        fraction = (100 - lower_sum) / (upper_sum - lower_sum)
    proportions = tuple(
        (lo + fraction * (hi - lo)) / 100 for lo, hi in zip(lower, upper, strict=True)
    )
    total = math.lcm(*(value.denominator for value in proportions))
    counts = tuple(int(value * total) for value in proportions)
    return verify_scalable_witness(reported, decimals=decimals, counts=counts)
