"""Exact planar anchor arithmetic and checked radial parameter bounds."""

from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path
import subprocess

from .radial_root_enclosure import checked_radial_root_enclosure
from .radial_root_separation import ratio_bound_candidates


def checked_planar_radial_bounds(
    first: tuple[int, int],
    second: tuple[int, int],
    r1: int,
    r2: int,
    scale: int,
    root_checker: Path,
    geometry_checker: Path,
) -> tuple[Fraction, Fraction]:
    """Return separated normalized-parameter bounds for supplied integer coordinates.

    Coordinates and radii must share a scale. The checker verifies the exact
    planar expressions and output bounds; arbitrary-real root interpretation,
    source identity, projection and field validity remain caller premises.
    """
    if (
        len(first) != 2
        or len(second) != 2
        or any(type(value) is not int for value in (*first, *second, r1, r2, scale))
    ):
        raise ValueError("Planar anchors, radii and precision must be exact integers")
    ax, ay = first
    bx, by = second
    dot = ax * bx + ay * by
    sum_squared = (ax + bx) ** 2 + (ay + by) ** 2
    difference_squared = (ax - bx) ** 2 + (ay - by) ** 2
    k = sum_squared * difference_squared
    u1, u2 = 2 * (r1 * r1 - dot), 2 * (r2 * r2 - dot)
    first_root = checked_radial_root_enclosure(u1, k, scale, root_checker)
    second_root = checked_radial_root_enclosure(u2, k, scale, root_checker)
    upper, lower = ratio_bound_candidates(u1, u2, scale, first_root, second_root)
    request = {
        "ax": ax,
        "ay": ay,
        "bx": bx,
        "by_": by,
        "r1": r1,
        "r2": r2,
        "scale": scale,
        "lo1": first_root.lower,
        "hi1": first_root.upper,
        "lo2": second_root.lower,
        "hi2": second_root.upper,
        "un": upper.numerator,
        "ud": upper.denominator,
        "ln": lower.numerator,
        "ld": lower.denominator,
    }
    process = subprocess.run(
        [str(geometry_checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError("Planar radial bounds do not certify strict order")
    if upper >= lower:
        raise ValueError("Checked planar ratio bounds are not strictly separated")
    return upper, lower
