"""Checked exact radial-ratio order for supplied positive root certificates."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
import subprocess


@dataclass(frozen=True)
class RadialRootPair:
    """Integer-scaled radii, anchor dot product, roots, and squared offset."""

    first_radius: int
    second_radius: int
    dot: int
    first_root: int
    second_root: int
    squared_offset: int

    def __post_init__(self) -> None:
        """Keep arithmetic exact, including rejecting boolean inputs."""
        if any(
            type(value) is not int
            for value in (
                self.first_radius,
                self.second_radius,
                self.dot,
                self.first_root,
                self.second_root,
                self.squared_offset,
            )
        ):
            raise ValueError("Radial root data must contain exact integers")


def checked_radial_ratio_order(
    pair: RadialRootPair, checker: Path
) -> tuple[Fraction, Fraction]:
    """Return exact ordered ratios when the supplied roots pass Lean.

    Root identities and integer arithmetic are checked. The caller owns the
    connection to anchor geometry and any inexact or irrational root bounds.
    """
    if pair.first_root <= 0 or pair.second_root <= 0:
        raise ValueError("Radial roots must be positive")
    first = Fraction(2 * (pair.first_radius**2 - pair.dot), pair.first_root)
    second = Fraction(2 * (pair.second_radius**2 - pair.dot), pair.second_root)
    request = {
        "n1": first.numerator,
        "d1": first.denominator,
        "n2": second.numerator,
        "d2": second.denominator,
        "r1": pair.first_radius,
        "r2": pair.second_radius,
        "dot": pair.dot,
        "s1": pair.first_root,
        "s2": pair.second_root,
        "k": pair.squared_offset,
    }
    process = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError("Formal radial-order checker refused the root data")
    if first >= second:
        raise ValueError("Checked radial ratios are not strictly ordered")
    return first, second
