"""Analytic H1 and two-cell total-variation boundary controls."""

from fractions import Fraction
from math import exp, isfinite, log, sqrt

Vector = tuple[Fraction, Fraction]


def h1_step(x: float, alpha: float) -> float:
    """Solve (I − α∂²)u=1{x≥0} on the real line with bounded tails."""
    if not isfinite(x) or not isfinite(alpha) or alpha <= 0:
        raise ValueError("coordinate and positive regularization must be finite")
    scale = sqrt(alpha)
    return 0.5 * exp(x / scale) if x < 0 else 1 - 0.5 * exp(-x / scale)


def transition_width(alpha: float) -> float:
    """Return the exact analytic 10–90 percent width, in coordinate units."""
    if not isfinite(alpha) or alpha <= 0:
        raise ValueError("regularization must be positive and finite")
    return 2 * sqrt(alpha) * log(5)


def tv_two_cell(y: Vector, penalty: Fraction) -> Vector:
    """Minimize ½||u−y||² + penalty*|u₂−u₁| with identity observations."""
    if (
        len(y) != 2
        or any(not isinstance(v, Fraction) for v in y)
        or not isinstance(penalty, Fraction)
        or penalty < 0
    ):
        raise ValueError("two rational observations and nonnegative penalty required")
    mean = (y[0] + y[1]) / 2
    difference = y[1] - y[0]
    magnitude = max(Fraction(0), abs(difference) - 2 * penalty)
    signed = magnitude if difference >= 0 else -magnitude
    return mean - signed / 2, mean + signed / 2


def noise_within(truth: Vector, observed: Vector, bound: Fraction) -> bool:
    """Check a known synthetic L2 noise bound without square-root rounding."""
    if (
        len(truth) != 2
        or len(observed) != 2
        or any(not isinstance(v, Fraction) for v in (*truth, *observed))
        or not isinstance(bound, Fraction)
        or bound < 0
    ):
        raise ValueError("two rational vectors and nonnegative noise bound required")
    return (
        sum(((a - b) ** 2 for a, b in zip(truth, observed, strict=True)), Fraction(0))
        <= bound**2
    )


def comparison_svg() -> str:
    """Render the H1 step and its unregularized synthetic target."""
    points = []
    for k in range(-60, 61):
        x = k / 20
        points.append(f"{160 + x * 40:.1f},{160 - h1_step(x, 0.25) * 120:.3f}")
    tv = tv_two_cell((Fraction(0), Fraction(1)), Fraction(1, 8))
    left = 160 - float(tv[0]) * 120
    right = 160 - float(tv[1]) * 120
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200" role="img" '
        'aria-label="H1 boundary blur and true step">'
        '<path d="M40 160H280 M160 160V35" fill="none" stroke="black"/>'
        '<path d="M40 160H160V40H280" fill="none" stroke="#a34129"/>'
        f'<polyline points="{" ".join(points)}" fill="none" stroke="#245f99"/>'
        f'<path d="M40 {left:.3f}H160V{right:.3f}H280" fill="none" stroke="#278044"/>'
        '<text x="42" y="20">step (red), H1 (blue), two-cell TV (green)</text>'
        '<text x="155" y="180">position</text></svg>'
    )
