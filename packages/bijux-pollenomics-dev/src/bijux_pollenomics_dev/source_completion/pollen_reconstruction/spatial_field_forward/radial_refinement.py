"""Mass-preserving refinement checks for conditional radial bounds."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class RingBound:
    """Exact mass and first-anchor interval for an already enclosed ring."""

    mass: Fraction
    lower: Fraction
    upper: Fraction

    def __post_init__(self) -> None:
        """Require an exact nonnegative mass and ordered unit bounds."""
        if not all(
            isinstance(v, Fraction) for v in (self.mass, self.lower, self.upper)
        ):
            raise ValueError("Ring inputs must be exact fractions")
        if self.mass < 0 or not 0 <= self.lower <= self.upper <= 1:
            raise ValueError("Ring mass and bounds are invalid")


def refine_ring(
    parent: RingBound, children: tuple[RingBound, ...]
) -> tuple[Fraction, Fraction]:
    """Return child weighted bounds only if their exact masses preserve the parent.

    The caller must separately establish that each child interval bounds the
    corresponding field. Numerical quadrature estimates are not exact masses.
    """
    if (
        not children
        or sum((child.mass for child in children), Fraction(0)) != parent.mass
    ):
        raise ValueError("Child ring masses do not equal the parent mass")
    if any(
        child.lower < parent.lower or child.upper > parent.upper for child in children
    ):
        raise ValueError(
            "Child ring enclosure is not contained in the parent enclosure"
        )
    lower = sum((child.mass * child.lower for child in children), Fraction(0))
    upper = sum((child.mass * child.upper for child in children), Fraction(0))
    return lower, upper


def checked_refine_ring(
    parent: RingBound, children: tuple[RingBound, ...], checker: str
) -> tuple[Fraction, Fraction]:
    """Check the exact scaled split with Lean before returning Python bounds."""
    import json
    import math
    import subprocess

    result = refine_ring(parent, children)
    rings = (parent, *children)
    mass_scale = math.lcm(*(ring.mass.denominator for ring in rings))
    bound_scale = math.lcm(
        *(value.denominator for ring in rings for value in (ring.lower, ring.upper))
    )

    def encode(ring: RingBound) -> dict[str, int]:
        return {
            "mass": int(ring.mass * mass_scale),
            "lower": int(ring.lower * bound_scale),
            "upper": int(ring.upper * bound_scale),
        }

    output_scale = mass_scale * bound_scale
    if (
        len(result) != 2
        or any(not isinstance(value, Fraction) for value in result)
        or any((value * output_scale).denominator != 1 for value in result)
    ):
        raise ValueError("Refined totals do not use the exact input scales")
    request = {
        "parent": encode(parent),
        "children": [encode(ring) for ring in children],
        "lower": int(result[0] * output_scale),
        "upper": int(result[1] * output_scale),
    }
    process = subprocess.run(
        [checker],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError("Formal split checker refused the scaled ring data")
    return result
