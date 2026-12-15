"""Exact planar anchor arithmetic and checked radial parameter bounds."""

from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path
import subprocess

from .radial_root_enclosure import checked_radial_root_enclosure
from .radial_root_separation import ratio_bound_candidates


def _checked_planar_radial_certificate(
    first: tuple[int, int],
    second: tuple[int, int],
    r1: int,
    r2: int,
    scale: int,
    root_checker: Path,
    geometry_checker: Path,
) -> tuple[Fraction, Fraction, dict[str, int]]:
    """Return checked normalized-parameter bounds and their certificate.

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
    return upper, lower, request


def checked_planar_radial_bounds(
    first: tuple[int, int],
    second: tuple[int, int],
    r1: int,
    r2: int,
    scale: int,
    root_checker: Path,
    geometry_checker: Path,
) -> tuple[Fraction, Fraction]:
    """Return checked normalized-parameter bounds for planar anchors.

    Coordinates and radii must share a scale. Real-root interpretation, source
    identity, projection and field validity remain caller premises.
    """
    upper, lower, _ = _checked_planar_radial_certificate(
        first, second, r1, r2, scale, root_checker, geometry_checker
    )
    return upper, lower


def checked_planar_mean_bounds(
    first: tuple[int, int],
    second: tuple[int, int],
    r1: int,
    r2: int,
    scale: int,
    root_checker: Path,
    geometry_checker: Path,
    mean_checker: Path,
) -> tuple[Fraction, Fraction]:
    """Return certified conditional mean bounds at the two radii.

    The first bound corresponds to the first radius, the second to the second.
    Their direction follows the signed anchor contrast. The mean formula and
    the interpretation of real roots remain caller premises.
    """
    upper, lower, request = _checked_planar_radial_certificate(
        first, second, r1, r2, scale, root_checker, geometry_checker
    )
    ax, ay = first
    bx, by = second
    sum_squared = (ax + bx) ** 2 + (ay + by) ** 2
    delta = (bx * bx + by * by) - (ax * ax + ay * ay)
    first_bound = Fraction(1, 2) + Fraction(delta, 2 * sum_squared) * (1 - upper)
    second_bound = Fraction(1, 2) + Fraction(delta, 2 * sum_squared) * (1 - lower)
    request.update(
        p1=first_bound.numerator,
        q1=first_bound.denominator,
        p2=second_bound.numerator,
        q2=second_bound.denominator,
    )
    process = subprocess.run(
        [str(mean_checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError("Planar mean bounds do not match the certificate")
    return first_bound, second_bound
