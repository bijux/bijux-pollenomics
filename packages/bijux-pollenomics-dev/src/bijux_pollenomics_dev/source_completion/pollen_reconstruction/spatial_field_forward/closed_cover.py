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


@dataclass(frozen=True)
class AnchorCoefficients:
    """A feasible pair of exact first- and second-anchor coefficients."""

    first: Fraction
    second: Fraction

    def __post_init__(self) -> None:
        """Require a nonnegative pair with a positive represented total."""
        if not all(isinstance(value, Fraction) for value in (self.first, self.second)):
            raise ValueError("Anchor coefficients must be exact fractions")
        if self.first < 0 or self.second < 0 or self.first + self.second <= 0:
            raise ValueError("Anchor coefficients require a positive total")

    @property
    def total(self) -> Fraction:
        """Return the common coefficient implied by both anchors."""
        return self.first + self.second

    @property
    def share(self) -> Fraction:
        """Return the first-anchor share of a positive total."""
        return self.first / self.total


def extremal_coefficients(
    bounds: dict[str, Interval],
) -> tuple[AnchorCoefficients, AnchorCoefficients]:
    """Return attaining corners for the conditional complementary coefficient box."""
    if set(bounds) != {"K", "B1", "B2"}:
        raise ValueError("Expected K, B1 and B2 coefficient intervals")
    k, b1, b2 = bounds["K"], bounds["B1"], bounds["B2"]
    if k.lower <= 0 or min(b1.lower, b2.lower) < 0:
        raise ValueError("Coefficients require positive K and nonnegative anchors")
    if b1.lower + b2.lower > k.upper or b1.upper + b2.upper < k.lower:
        raise ValueError("Coefficient intervals cannot satisfy B1 + B2 = K")
    low_first = max(b1.lower, k.lower - b2.upper)
    high_first = min(b1.upper, k.upper - b2.lower)
    return (
        AnchorCoefficients(low_first, min(b2.upper, k.upper - low_first)),
        AnchorCoefficients(high_first, max(b2.lower, k.lower - high_first)),
    )


def first_share(bounds: dict[str, Interval]) -> Interval:
    """Return exact extrema subject to the represented box and B1 + B2 = K.

    Attainment is conditional on the supplied coefficient box, not on the
    original physical integration reaching those corners.
    """
    low, high = extremal_coefficients(bounds)
    return Interval(low.share, high.share)


def retained_coefficients(
    raw: bytes, expected_sha256: str
) -> dict[tuple[str, str], dict[str, Interval]]:
    """Read the six coefficient boxes after authenticating the supplied bytes."""
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Captured coefficient source identity differs")
    source: dict[str, Any] = json.loads(raw)
    if (
        source.get("schema_version")
        != "continuous-receiver-angle-moments-numerical-result.v1"
    ):
        raise ValueError("Unexpected captured coefficient source schema")
    cases: dict[tuple[str, str], dict[str, Interval]] = {}
    for case in source["cases"]:
        key = (case["core"], case["taxon"])
        if key in cases:
            raise ValueError("Repeated coefficient case")
        values = case["coefficient_bounds"]
        cases[key] = {
            name: Interval(*(Fraction(item) for item in value))
            for name, value in values.items()
        }
    if set(cases) != {
        (core, taxon)
        for core in ("BOKE", "BUS", "SOLSOE83")
        for taxon in ("Betula", "Ulmus")
    }:
        raise ValueError("Captured coefficient roster differs")
    return cases


def retained_shares(
    raw: bytes, expected_sha256: str
) -> dict[tuple[str, str], Interval]:
    """Return conditional first-anchor shares for the authenticated source."""
    return {
        key: first_share(bounds)
        for key, bounds in retained_coefficients(raw, expected_sha256).items()
    }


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
