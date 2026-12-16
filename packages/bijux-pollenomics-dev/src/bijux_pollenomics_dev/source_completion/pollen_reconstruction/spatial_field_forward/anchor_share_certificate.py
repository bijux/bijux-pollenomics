"""Bind retained complementary anchor boxes to the verified share checker."""

from __future__ import annotations

from fractions import Fraction
import json
from math import lcm
from pathlib import Path
import subprocess

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
    closed_cover,
)


def _encode(bounds: dict[str, closed_cover.Interval]) -> dict[str, int]:
    low, high = closed_cover.extremal_coefficients(bounds)
    total, first, second = bounds["K"], bounds["B1"], bounds["B2"]
    values: dict[str, Fraction] = {
        "firstLower": first.lower,
        "firstUpper": first.upper,
        "secondLower": second.lower,
        "secondUpper": second.upper,
        "totalLower": total.lower,
        "totalUpper": total.upper,
        "lowFirst": low.first,
        "lowSecond": low.second,
        "highFirst": high.first,
        "highSecond": high.second,
    }
    scale = lcm(*(value.denominator for value in values.values()))
    return {
        name: value.numerator * (scale // value.denominator)
        for name, value in values.items()
    }


def checked_shares(
    raw: bytes, expected_sha256: str, checker: Path
) -> dict[tuple[str, str], closed_cover.Interval]:
    """Publish share extrema only after the supplied checker accepts every box."""
    coefficients = closed_cover.retained_coefficients(raw, expected_sha256)
    selected = sorted(coefficients.items())
    claims = [_encode(bounds) for _, bounds in selected]
    shares = {}
    for (key, bounds), claim in zip(selected, claims, strict=True):
        low = Fraction(claim["lowFirst"], claim["lowFirst"] + claim["lowSecond"])
        high = Fraction(claim["highFirst"], claim["highFirst"] + claim["highSecond"])
        actual = closed_cover.first_share(bounds)
        if actual != closed_cover.Interval(low, high):
            raise ValueError("Anchor share result differs from checker input")
        shares[key] = actual
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(claims).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    if result.returncode != 0 or result.stdout != b"anchor-share-accepted\n":
        raise ValueError("Anchor share checker refused")
    return shares
