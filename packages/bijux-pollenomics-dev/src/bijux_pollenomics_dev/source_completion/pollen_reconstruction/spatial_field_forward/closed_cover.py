"""Exact closed-cover comparisons conditional on captured two-anchor coefficients."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Interval:
    """A closed exact rational interval."""

    lower: Fraction
    upper: Fraction

    def __post_init__(self) -> None:
        """Require exact ordered endpoints for the represented interval."""
        if not all(isinstance(value, Fraction) for value in (self.lower, self.upper)):
            raise ValueError("Interval endpoints must be exact fractions")
        if self.lower > self.upper:
            raise ValueError("Interval endpoints are reversed")


def first_share(bounds: dict[str, Interval]) -> Interval:
    """Enclose B1/K under the additional premise B1 + B2 = K.

    The interval is a conservative enclosure; it does not assert that every
    enclosed share is attained by the original coefficient computation.
    """
    if set(bounds) != {"K", "B1", "B2"}:
        raise ValueError("Expected K, B1 and B2 coefficient intervals")
    k, b1, b2 = bounds["K"], bounds["B1"], bounds["B2"]
    if k.lower <= 0 or min(b1.lower, b2.lower) < 0:
        raise ValueError("Coefficients require positive K and nonnegative anchors")
    if b1.lower + b2.lower > k.upper or b1.upper + b2.upper < k.lower:
        raise ValueError("Coefficient intervals cannot satisfy B1 + B2 = K")
    lo = max(b1.lower / k.upper, 1 - b2.upper / k.lower, Fraction(0))
    hi = min(b1.upper / k.lower, 1 - b2.lower / k.upper, Fraction(1))
    if lo > hi:
        raise ValueError("No complementary first-anchor share is admitted")
    return Interval(lo, hi)


def retained_shares(
    raw: bytes, expected_sha256: str
) -> dict[tuple[str, str], Interval]:
    """Read the six source boxes only after authenticating the supplied bytes."""
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Captured coefficient source identity differs")
    source: dict[str, Any] = json.loads(raw)
    if (
        source.get("schema_version")
        != "continuous-receiver-angle-moments-numerical-result.v1"
    ):
        raise ValueError("Unexpected captured coefficient source schema")
    cases: dict[tuple[str, str], Interval] = {}
    for case in source["cases"]:
        key = (case["core"], case["taxon"])
        if key in cases:
            raise ValueError("Repeated coefficient case")
        values = case["coefficient_bounds"]
        cases[key] = first_share(
            {
                name: Interval(*(Fraction(item) for item in value))
                for name, value in values.items()
            }
        )
    if set(cases) != {
        (core, taxon)
        for core in ("BOKE", "BUS", "SOLSOE83")
        for taxon in ("Betula", "Ulmus")
    }:
        raise ValueError("Captured coefficient roster differs")
    return cases


def strict_order(left: Interval, right: Interval) -> int:
    """Return -1 or 1 only for separated boxes; overlapping boxes are inconclusive."""
    if left.upper < right.lower:
        return -1
    if right.upper < left.lower:
        return 1
    return 0


def equivalent_cover(
    x: Fraction, y: Fraction, h: Fraction, g: Fraction
) -> tuple[Fraction, Fraction]:
    """Return normalized first taxon and its cover-dependent anchor weight.

    Each taxon's own positive homogeneous response and PPE must first be divided
    out. Covers are complementary at each anchor and h/g are the corresponding
    taxon-specific first-anchor shares; this is not a common geometric weight.
    """
    if not all(isinstance(value, Fraction) for value in (x, y, h, g)):
        raise ValueError("Cover and anchor shares must be exact fractions")
    if not all(Fraction(0) <= value <= Fraction(1) for value in (x, y)):
        raise ValueError("Cover fractions must lie in [0, 1]")
    if not all(Fraction(0) < value < Fraction(1) for value in (h, g)):
        raise ValueError("Anchor shares must lie strictly inside (0, 1)")
    a = h * x + (1 - h) * y
    b = g * (1 - x) + (1 - g) * (1 - y)
    total = a + b
    return a / total, (h * (1 - y) + g * y) / total


def checked_equivalent_cover(
    x: Fraction, y: Fraction, h: Fraction, g: Fraction, checker: Path
) -> tuple[Fraction, Fraction]:
    """Check the exact two-taxon result under the supplied share premises.

    The caller owns the link between the anchor shares and physical coefficients.
    The checker establishes the finite arithmetic claim, not source provenance or
    a refinement proof for this Python adapter.
    """
    import math
    import subprocess

    result = equivalent_cover(x, y, h, g)
    scale = math.lcm(*(value.denominator for value in (x, y, h, g)))
    sx, sy, sh, sg = (int(value * scale) for value in (x, y, h, g))
    a = sh * sx + (scale - sh) * sy
    b = sg * (scale - sx) + (scale - sg) * (scale - sy)
    numerator = sh * (scale - sy) + sg * sy
    total = a + b
    if total <= 0 or result != (Fraction(a, total), Fraction(numerator, total)):
        raise ValueError("Closed-cover output differs from its exact responses")
    process = subprocess.run(
        [str(checker)],
        input=json.dumps(
            {
                "d": scale,
                "x": sx,
                "y": sy,
                "h": sh,
                "g": sg,
                "cover_num": result[0].numerator,
                "cover_den": result[0].denominator,
                "weight_num": result[1].numerator,
                "weight_den": result[1].denominator,
            }
        ).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError("Formal closed-cover checker refused the inputs")
    return result
