"""Checked separation of ratios using exact scaled root enclosures."""

from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path
import subprocess

from .radial_root_enclosure import RadialRootEnclosure, checked_radial_root_enclosure


def ratio_bound_candidates(
    u1: int,
    u2: int,
    scale: int,
    first: RadialRootEnclosure,
    second: RadialRootEnclosure,
) -> tuple[Fraction, Fraction]:
    """Construct unverified signed ratio-bound candidates on one scale.

    The caller must validate the root enclosures and resulting candidates.
    """
    values = (
        u1,
        u2,
        scale,
        first.lower,
        first.upper,
        first.scale,
        second.lower,
        second.upper,
        second.scale,
    )
    if any(type(value) is not int for value in values) or scale <= 0:
        raise ValueError("Radial bound candidates require exact integer inputs")
    if first.scale != scale or second.scale != scale:
        raise ValueError("Radial root enclosures must use the common scale")
    upper_denominator = first.lower if u1 >= 0 else first.upper
    lower_denominator = second.upper if u2 >= 0 else second.lower
    if upper_denominator <= 0 or lower_denominator <= 0:
        raise ValueError("Radial enclosure denominators must be positive")
    return Fraction(u1 * scale, upper_denominator), Fraction(
        u2 * scale, lower_denominator
    )


def checked_separated_ratio_bounds(
    u1: int, u2: int, k: int, scale: int, root_checker: Path, order_checker: Path
) -> tuple[Fraction, Fraction]:
    """Return a checked upper first bound and lower second bound when separated.

    The bounds cover represented positive rational exact roots under the Lean
    theorem. Arbitrary real-root interpretation and geometry remain premises.
    Overlapping bounds are inconclusive and are refused.
    """
    first = checked_radial_root_enclosure(u1, k, scale, root_checker)
    second = checked_radial_root_enclosure(u2, k, scale, root_checker)
    upper, lower = ratio_bound_candidates(u1, u2, scale, first, second)
    request = {
        "u1": u1,
        "u2": u2,
        "k": k,
        "scale": scale,
        "lo1": first.lower,
        "hi1": first.upper,
        "lo2": second.lower,
        "hi2": second.upper,
        "un": upper.numerator,
        "ud": upper.denominator,
        "ln": lower.numerator,
        "ld": lower.denominator,
    }
    process = subprocess.run(
        [str(order_checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError("Radial enclosures do not certify strict order")
    if upper >= lower:
        raise ValueError("Checked radial ratio bounds are not strictly separated")
    return upper, lower
