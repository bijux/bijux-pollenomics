"""Exact monotone chronology candidates and control-support comparisons."""

from fractions import Fraction


def age(depth: Fraction, candidate: int) -> Fraction:
    """Evaluate one of two monotone unit-interval chronology candidates."""
    if (
        not isinstance(depth, Fraction)
        or not 0 <= depth <= 1
        or type(candidate) is not int
        or candidate not in (0, 1)
    ):
        raise ValueError("unit depth and candidate 0 or 1 required")
    bump = max(Fraction(0), min(depth - Fraction(1, 4), Fraction(3, 4) - depth)) / 2
    return depth + candidate * bump


def separates(depths: tuple[Fraction, ...]) -> bool:
    """Decide whether the named chronology candidates differ at any control."""
    if not depths:
        raise ValueError("a nonempty exact control design is required")
    values = tuple((age(d, 0), age(d, 1)) for d in depths)
    return any(left != right for left, right in values)
