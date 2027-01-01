"""Exact finite directional receiver controls for two angular harmonics."""

from fractions import Fraction

# Rows are (cos(theta), cos(theta)+cos(3 theta)); the third receiver is extra.
ROWS = {
    "0": (Fraction(1), Fraction(2)),
    "pi": (Fraction(-1), Fraction(-2)),
    "pi/3": (Fraction(1, 2), Fraction(-1, 2)),
}


def _rows(receivers: tuple[str, ...]) -> tuple[tuple[Fraction, Fraction], ...]:
    if (
        not receivers
        or any(not isinstance(name, str) or name not in ROWS for name in receivers)
        or len(set(receivers)) != len(receivers)
    ):
        raise ValueError("distinct supported receiver orientations are required")
    return tuple(ROWS[name] for name in receivers)


def observations(
    a: Fraction, b: Fraction, receivers: tuple[str, ...]
) -> tuple[Fraction, ...]:
    """Evaluate the normalized nonnegative truncated field on selected receivers."""
    if any(type(value) is not Fraction for value in (a, b)) or abs(a) + abs(b) > 1:
        raise ValueError("exact coefficients with |a|+|b|<=1 are required")
    return tuple(1 + (a * x + b * y) / 6 for x, y in _rows(receivers))


def linear_identification(receivers: tuple[str, ...]) -> bool:
    """Whether the first harmonic coefficient is identified on the full plane."""
    rows = _rows(receivers)
    if any(a * d - b * c != 0 for a, b in rows for c, d in rows):
        return True
    return any(a != 0 and b == 0 for a, b in rows)


def feasible_first_moments(
    candidates: tuple[tuple[Fraction, Fraction], ...],
    receivers: tuple[str, ...],
    measured: tuple[Fraction, ...],
) -> tuple[Fraction, ...]:
    """Return first Fourier moments for compatible finite nonnegative fields."""
    if (
        not candidates
        or len(measured) != len(receivers)
        or any(type(x) is not Fraction for x in measured)
    ):
        raise ValueError("nonempty candidates and aligned exact observations required")
    predicted = tuple(observations(a, b, receivers) for a, b in candidates)
    return tuple(
        sorted(
            {
                a / 2
                for (a, _), value in zip(candidates, predicted, strict=True)
                if value == measured
            }
        )
    )
