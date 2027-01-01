"""Exact local geometry-versus-vegetation response controls."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Comparison:
    """Predictions under matched first-order geometry and vegetation changes."""

    geometry_response: Fraction
    vegetation_response: Fraction
    compensated_response: Fraction
    compensated_vegetation: Fraction


def compare_changes(
    step: Fraction, curvature: Fraction, background: Fraction
) -> Comparison:
    """Evaluate admissible paths for F(g,v)=background+g+v+curvature*g².

    Both changes share the same fixed background. The represented domain is
    g,v in [0,1/2], step in [0,1/4], curvature in [0,1], background in [0,1/2].
    """
    if (
        any(type(x) is not Fraction for x in (step, curvature, background))
        or not 0 <= step <= Fraction(1, 4)
        or not 0 <= curvature <= 1
        or not 0 <= background <= Fraction(1, 2)
    ):
        raise ValueError("Exact inputs must satisfy the stated nonnegative domain")
    adjustment = step + curvature * step**2
    if adjustment > Fraction(1, 2):
        raise ValueError("The compensated vegetation state is outside the domain")
    geometry = background + step + curvature * step**2
    vegetation = background + step
    return Comparison(geometry, vegetation, background + adjustment, adjustment)
