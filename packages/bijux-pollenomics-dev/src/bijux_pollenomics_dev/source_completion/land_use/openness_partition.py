"""Bound an assumed land-use partition without identifying historical causes."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Witness:
    """One exact physical allocation on a common declared area denominator."""

    used: Fraction
    open_in_used: Fraction
    open_in_unused: Fraction
    used_openness: Fraction | None
    unused_openness: Fraction | None


def _fraction(value: Fraction, name: str) -> None:
    """Require exact unit-interval fractions at the calculation boundary."""
    if type(value) is not Fraction or not 0 <= value <= 1:
        raise ValueError(f"{name} must be an exact fraction in [0,1]")


def used_fraction_bounds(
    open_cover: Fraction, cereal_in_used: Fraction
) -> tuple[Fraction, Fraction]:
    """Give sharp physical bounds when the cereal subset is assumed used land.

    This assumes one common denominator and a nonnegative cereal component
    nested in both open cover and used land. It says nothing about whether the
    source cereal type represents cultivation or whether extreme allocations
    are ecologically plausible.
    """
    _fraction(open_cover, "open cover")
    _fraction(cereal_in_used, "cereal component")
    if cereal_in_used > open_cover:
        raise ValueError("Nested cereal component exceeds open cover")
    return cereal_in_used, Fraction(1)


def non_cereal_remainder(open_cover: Fraction, cereal: Fraction) -> Fraction:
    """Return the explicitly nested source remainder without double counting."""
    used_fraction_bounds(open_cover, cereal)
    return open_cover - cereal


def allocate(
    open_cover: Fraction,
    used: Fraction,
    cereal_in_used: Fraction,
    *,
    open_used: Fraction | None = None,
) -> Witness:
    """Construct a feasible allocation or refuse incompatible nested inputs."""
    low, high = used_fraction_bounds(open_cover, cereal_in_used)
    _fraction(used, "used fraction")
    if not low <= used <= high:
        raise ValueError("Used fraction cannot contain the assumed cereal subset")
    lower = max(cereal_in_used, open_cover + used - 1, Fraction(0))
    upper = min(used, open_cover)
    if open_used is None:
        open_used = lower
    else:
        _fraction(open_used, "open used fraction")
    if not lower <= open_used <= upper:
        raise ValueError("Open used allocation violates common support")
    open_unused = open_cover - open_used
    if open_used > used or open_unused > 1 - used:
        raise ValueError("No common physical allocation")
    return Witness(
        used=used,
        open_in_used=open_used,
        open_in_unused=open_unused,
        used_openness=open_used / used if used else None,
        unused_openness=open_unused / (1 - used) if used < 1 else None,
    )


def union_bounds(first: Fraction, second: Fraction) -> tuple[Fraction, Fraction]:
    """Return attainable union bounds without assuming disjoint area."""
    _fraction(first, "first area")
    _fraction(second, "second area")
    return max(first, second), min(Fraction(1), first + second)


def union_witness(first: Fraction, second: Fraction, overlap: Fraction) -> Fraction:
    """Return an attainable union for one explicit common-area intersection."""
    _fraction(first, "first area")
    _fraction(second, "second area")
    _fraction(overlap, "overlap")
    if not max(Fraction(0), first + second - 1) <= overlap <= min(first, second):
        raise ValueError("Overlap cannot exist on the common area")
    return first + second - overlap


@dataclass(frozen=True)
class Measure:
    """One source quantity with explicit units and matched support identity."""

    value: Fraction
    quantity: str
    unit: str
    place: str
    period: str
    support_verified: bool


def difference(first: Measure, second: Measure) -> Fraction:
    """Subtract only the same quantity, unit and verified place-period support."""
    for measure in (first, second):
        _fraction(measure.value, "measurement")
        if any(
            not isinstance(value, str) or not value.strip()
            for value in (measure.quantity, measure.unit, measure.place, measure.period)
        ):
            raise ValueError("Measurement identity is incomplete")
        if type(measure.support_verified) is not bool or not measure.support_verified:
            raise ValueError("Matched support is not established")
    if (first.quantity, first.unit, first.place, first.period) != (
        second.quantity,
        second.unit,
        second.place,
        second.period,
    ):
        raise ValueError("Quantities, units or place-period support differ")
    return first.value - second.value


def sum_disjoint_open_areas(first: Measure, second: Measure) -> Fraction:
    """Sum only the declared used and unused open parts on matched support."""
    for measure in (first, second):
        _fraction(measure.value, "measurement")
        if type(measure.support_verified) is not bool or not measure.support_verified:
            raise ValueError("Matched support is not established")
    if (
        {first.quantity, second.quantity} != {"open_in_used", "open_in_unused"}
        or first.unit != "fraction"
        or second.unit != "fraction"
        or any(
            not isinstance(value, str) or not value.strip()
            for value in (first.place, first.period, second.place, second.period)
        )
        or (first.place, first.period) != (second.place, second.period)
    ):
        raise ValueError("Only matched disjoint open-area parts may be added")
    total = first.value + second.value
    if total > 1:
        raise ValueError("Disjoint open areas exceed the common area")
    return total


def openness_prediction(
    used: Fraction, used_openness: Fraction, unused_openness: Fraction
) -> Fraction:
    """Predict whole-area openness under a declared two-part allocation."""
    _fraction(used, "used fraction")
    _fraction(used_openness, "used openness")
    _fraction(unused_openness, "unused openness")
    return used * used_openness + (1 - used) * unused_openness


def crop_fraction_bounds(
    cereal: Fraction, min_cereal_share: Fraction, max_cereal_share: Fraction
) -> tuple[Fraction, Fraction]:
    """Bound crop area conditional on a cereal fraction within crop area.

    A zero lower share leaves the upper crop bound at the physical total area;
    it does not justify division by zero or prove any crop area is observed.
    """
    for value, label in (
        (cereal, "cereal fraction"),
        (min_cereal_share, "minimum cereal share"),
        (max_cereal_share, "maximum cereal share"),
    ):
        _fraction(value, label)
    if min_cereal_share > max_cereal_share:
        raise ValueError("Cereal share bounds are reversed")
    if max_cereal_share == 0:
        if cereal:
            raise ValueError("Positive cereal is incompatible with zero cereal share")
        return Fraction(0), Fraction(1)
    lower = cereal / max_cereal_share
    upper = (
        min(Fraction(1), cereal / min_cereal_share) if min_cereal_share else Fraction(1)
    )
    if lower > upper:
        raise ValueError("No physically feasible crop fraction")
    return lower, upper
