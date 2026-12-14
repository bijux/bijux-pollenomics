"""Exact checked square brackets for radial root expressions."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import json
import math
from pathlib import Path
import subprocess


@dataclass(frozen=True)
class RadialRootEnclosure:
    """Integer endpoints and a common scale for a radial-root enclosure."""

    lower: int
    upper: int
    scale: int

    @property
    def lower_fraction(self) -> Fraction:
        """Return the exact lower endpoint."""
        return Fraction(self.lower, self.scale)

    @property
    def upper_fraction(self) -> Fraction:
        """Return the exact upper endpoint."""
        return Fraction(self.upper, self.scale)


def checked_radial_root_enclosure(
    u: int, k: int, scale: int, checker: Path
) -> RadialRootEnclosure:
    """Check adjacent scaled integer squares around u² + k.

    The root expression and its connection to physical anchor geometry are
    caller premises. The Lean theorem covers the squared integer inequalities
    and rational exact roots, not an arbitrary-real square-root operation.
    """
    if any(type(value) is not int for value in (u, k, scale)):
        raise ValueError("Radial root inputs must be exact integers")
    if k <= 0 or scale <= 0:
        raise ValueError("Radial offset and scale must be positive")
    lower = math.isqrt((u * u + k) * scale * scale)
    upper = lower + 1
    request = {"u": u, "k": k, "scale": scale, "lower": lower, "upper": upper}
    process = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError("Formal radial-root checker refused the enclosure")
    return RadialRootEnclosure(lower, upper, scale)
