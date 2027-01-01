"""Exact finite residence-law controls for exponential taxon survival."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction


def _law(law: Mapping[int, Fraction]) -> tuple[tuple[int, Fraction], ...]:
    if (
        not law
        or any(type(time) is not int or time <= 0 for time in law)
        or any(not isinstance(p, Fraction) or p < 0 for p in law.values())
        or sum(law.values()) != 1
    ):
        raise ValueError(
            "Residence law needs positive integer times and unit probability"
        )
    return tuple(sorted(law.items()))


def survival_ratio(
    numerator: Mapping[int, Fraction],
    denominator: Mapping[int, Fraction],
    per_unit_survival: Fraction,
) -> Fraction:
    """Evaluate the Laplace-transform ratio at q = exp(-rate), exactly in q."""
    first, second = _law(numerator), _law(denominator)
    if not isinstance(per_unit_survival, Fraction) or not 0 < per_unit_survival <= 1:
        raise ValueError("Per-unit survival must be an exact rational in (0, 1]")

    def transform(law: tuple[tuple[int, Fraction], ...]) -> Fraction:
        return sum((p * per_unit_survival**t for t, p in law), Fraction())

    return transform(first) / transform(second)


def compatible_rates(
    numerator: Mapping[int, Fraction],
    denominator: Mapping[int, Fraction],
    candidates: Sequence[Fraction],
    observed: Fraction,
    tolerance: Fraction,
) -> tuple[Fraction, ...]:
    """List admitted survival factors whose ratio is within an absolute error."""
    if (
        not candidates
        or not isinstance(observed, Fraction)
        or observed < 0
        or not isinstance(tolerance, Fraction)
        or tolerance < 0
    ):
        raise ValueError("Finite candidates and nonnegative exact data are required")
    return tuple(
        q
        for q in candidates
        if abs(survival_ratio(numerator, denominator, q) - observed) <= tolerance
    )
