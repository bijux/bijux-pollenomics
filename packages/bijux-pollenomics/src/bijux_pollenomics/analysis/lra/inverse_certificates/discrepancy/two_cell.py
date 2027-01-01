"""Exact finite-area fibers under explicitly bounded discrepancy."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Interval:
    """Attained lower and upper values in a nonempty fiber."""

    low: Fraction
    high: Fraction


def one_receiver(
    observation: Fraction | None, discrepancy: Fraction
) -> tuple[Interval, Interval, Interval] | None:
    """Return two pointwise cover ranges and their sharp equal-area mean range.

    The observation is y=x₁+d, with 0≤x₁,x₂≤1 and |d|≤discrepancy.
    Zero additional observation noise is assumed. A missing y is unavailable.
    """
    if type(discrepancy) is not Fraction or discrepancy < 0:
        raise ValueError("a finite nonnegative discrepancy bound is required")
    if observation is None:
        return None
    if type(observation) is not Fraction or not 0 <= observation <= 1:
        raise ValueError("an exact unit-interval observation is required")
    low = max(Fraction(), observation - discrepancy)
    high = min(Fraction(1), observation + discrepancy)
    return (
        Interval(low, high),
        Interval(Fraction(), Fraction(1)),
        Interval(low / 2, (high + 1) / 2),
    )


def dual_lower(
    observation: Fraction, discrepancy: Fraction, multiplier: Fraction
) -> Fraction:
    """Evaluate a valid LP dual lower bound for the two-cell area mean."""
    if (
        type(observation) is not Fraction
        or not 0 <= observation <= 1
        or type(discrepancy) is not Fraction
        or discrepancy < 0
        or type(multiplier) is not Fraction
    ):
        raise ValueError("valid exact observation, bound and multiplier required")
    return (
        multiplier * observation
        + min(Fraction(), Fraction(1, 2) - multiplier)
        - discrepancy * abs(multiplier)
    )


def balanced_pair(
    first: Fraction, second: Fraction, bound: Fraction
) -> tuple[Interval, Interval, Fraction] | None:
    """Two observed cells with d₁+d₂=0 share one exactly identified mean."""
    if (
        any(type(v) is not Fraction for v in (first, second, bound))
        or not 0 <= first <= 1
        or not 0 <= second <= 1
        or bound < 0
    ):
        raise ValueError("unit observations and nonnegative exact bound required")
    # d₂=-d₁ and 0≤x_i≤1 imply joint bounds on d₁.
    low_d = max(-bound, first - 1, -second)
    high_d = min(bound, first, 1 - second)
    if low_d > high_d:
        return None
    return (
        Interval(first - high_d, first - low_d),
        Interval(second + low_d, second + high_d),
        (first + second) / 2,
    )


@dataclass(frozen=True)
class History:
    """Joint two-period physical cover and discrepancy witness."""

    identity: str
    old_cover: tuple[Fraction, Fraction]
    new_cover: tuple[Fraction, Fraction]
    old_discrepancy: Fraction
    new_discrepancy: Fraction


def change_bounds(
    histories: tuple[History, ...], old_y: Fraction, new_y: Fraction, bound: Fraction
) -> tuple[Fraction, Fraction, tuple[str, ...], tuple[str, ...]] | None:
    """Exhaust a declared finite joint history family without independent re-pairing."""
    if (
        not isinstance(histories, tuple)
        or not histories
        or any(not isinstance(h, History) for h in histories)
    ):
        raise ValueError("a nonempty finite joint history family is required")
    if any(type(v) is not Fraction for v in (old_y, new_y, bound)) or bound < 0:
        raise ValueError("exact observations and a nonnegative bound are required")
    names: set[str] = set()
    feasible = []
    for h in histories:
        if (
            type(h.identity) is not str
            or not h.identity
            or h.identity != h.identity.strip()
            or h.identity in names
            or any(
                not isinstance(v, tuple)
                or len(v) != 2
                or any(type(x) is not Fraction or not 0 <= x <= 1 for x in v)
                for v in (h.old_cover, h.new_cover)
            )
            or type(h.old_discrepancy) is not Fraction
            or type(h.new_discrepancy) is not Fraction
        ):
            raise ValueError(
                "named finite histories require exact feasible cover values"
            )
        names.add(h.identity)
        if (
            abs(h.old_discrepancy) <= bound
            and abs(h.new_discrepancy) <= bound
            and h.old_cover[0] + h.old_discrepancy == old_y
            and h.new_cover[0] + h.new_discrepancy == new_y
        ):
            feasible.append(
                (
                    h.identity,
                    (sum(h.new_cover, Fraction()) - sum(h.old_cover, Fraction())) / 2,
                )
            )
    if not feasible:
        return None
    lower, upper = min(x[1] for x in feasible), max(x[1] for x in feasible)
    return (
        lower,
        upper,
        tuple(x[0] for x in feasible if x[1] == lower),
        tuple(x[0] for x in feasible if x[1] == upper),
    )
