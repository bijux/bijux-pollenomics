"""Exact two-cell regularity selection under declared synthetic observations."""

from fractions import Fraction

Vector = tuple[Fraction, Fraction]


def _validate(x: Vector) -> None:
    if len(x) != 2 or any(not isinstance(v, Fraction) for v in x):
        raise ValueError("two exact rational coordinates are required")


def _clip(value: Fraction) -> Fraction:
    return min(Fraction(1), max(Fraction(0), value))


def fit(observed: Vector, penalty: Fraction) -> Vector:
    """Select a constant or unrestricted two-cell cover by penalized fit."""
    _validate(observed)
    if not isinstance(penalty, Fraction) or penalty < 0:
        raise ValueError("penalty must be a nonnegative exact fraction")
    mean = _clip(sum(observed, Fraction(0)) / 2)
    constant = (mean, mean)
    unrestricted = (_clip(observed[0]), _clip(observed[1]))
    loss_constant = sum((a - b) ** 2 for a, b in zip(observed, constant, strict=True))
    loss_full = sum((a - b) ** 2 for a, b in zip(observed, unrestricted, strict=True))
    return unrestricted if loss_full + penalty < loss_constant else constant


def squared_error(estimate: Vector, truth: Vector) -> Fraction:
    """Return the two-cell squared error on admissible true cover."""
    _validate(estimate)
    _validate(truth)
    if any(not 0 <= value <= 1 for value in truth):
        raise ValueError("truth lies outside the two-cell cover family")
    return sum(
        ((a - b) ** 2 for a, b in zip(estimate, truth, strict=True)), Fraction(0)
    )
