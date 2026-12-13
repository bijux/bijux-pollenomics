"""Check finite exact slope bounds against the maintained depth consumer."""

from __future__ import annotations

from fractions import Fraction
from itertools import combinations
import json
import math
from pathlib import Path
import subprocess

from .depth_chronology import Band, _ordered, slope_certificate


def check_slope_interval(bands: tuple[Band, ...], checker: Path) -> bool:
    """Certify whether any nonnegative rational lies in all pairwise bounds.

    Source identity, exact depth decoding and the construction of pairwise
    slope bounds remain host responsibilities. A feasible mathematical line
    is not evidence of a physical accumulation model.
    """
    rows = _ordered(bands)
    lower: list[Fraction] = []
    upper: list[Fraction] = []
    pairs: list[tuple[int, int, int]] = []
    depth_scale = math.lcm(*(row.depth.denominator for row in rows))
    for i, j in combinations(range(len(rows)), 2):
        a, b = rows[i], rows[j]
        depth = b.depth - a.depth
        lower.append(Fraction(b.lower - a.upper) / depth)
        upper.append(Fraction(b.upper - a.lower) / depth)
        pairs.append(
            (
                (b.lower - a.upper) * depth_scale,
                (b.upper - a.lower) * depth_scale,
                int(depth * depth_scale),
            )
        )
    actual = slope_certificate(rows)
    maximum, minimum = max(Fraction(0), *lower), min(upper)
    if actual.lower != maximum or actual.upper != minimum:
        raise ValueError("Consumer slope bounds differ from source pairs")
    scale = math.lcm(
        *(value.denominator for value in (*lower, *upper, maximum, minimum))
    )
    request = {
        "pairs": [
            {
                "lowerNumerator": low,
                "upperNumerator": high,
                "depth": depth,
                "lowerScaled": int(low_bound * scale),
                "upperScaled": int(high_bound * scale),
            }
            for (low, high, depth), low_bound, high_bound in zip(
                pairs, lower, upper, strict=True
            )
        ],
        "scale": scale,
        "maximum": int(maximum * scale),
        "minimum": int(minimum * scale),
        "compatible": maximum <= minimum,
    }
    process = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError("Formal rational slope-bound checker refused")
    return maximum <= minimum
