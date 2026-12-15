"""Exact, checker-bound pointwise inverse-square anchor fractions."""

from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path
import subprocess


def checked_pointwise_anchor_fraction(
    first: tuple[int, int],
    second: tuple[int, int],
    target_numerator: tuple[int, int],
    target_scale: int,
    checker: Path,
) -> Fraction:
    """Return the first-anchor field fraction at an exactly represented point.

    The target coordinates are ``target_numerator / target_scale`` in the
    same planar units as the integer anchors. Source identity, projection and
    the choice of inverse-square field are caller premises.
    """
    if any(len(point) != 2 for point in (first, second, target_numerator)):
        raise ValueError("Field coordinates must be planar pairs")
    values = (*first, *second, *target_numerator, target_scale)
    if any(type(value) is not int for value in values) or target_scale == 0:
        raise ValueError("Field coordinates require exact integers and nonzero scale")
    ax, ay = first
    bx, by = second
    x, y = target_numerator
    first_distance = (x - ax * target_scale) ** 2 + (y - ay * target_scale) ** 2
    second_distance = (x - bx * target_scale) ** 2 + (y - by * target_scale) ** 2
    total = first_distance + second_distance
    if first == second or total == 0:
        raise ValueError("Field anchors must be distinct")
    fraction = Fraction(second_distance, total)
    request = {
        "ax": ax,
        "ay": ay,
        "bx": bx,
        "by_": by,
        "x": x,
        "y": y,
        "scale": target_scale,
        "p": fraction.numerator,
        "q": fraction.denominator,
    }
    process = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError("Pointwise field fraction does not match the certificate")
    return fraction
