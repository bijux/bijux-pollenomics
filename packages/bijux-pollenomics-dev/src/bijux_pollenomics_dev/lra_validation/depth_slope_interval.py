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

    Source identity and rational depth decoding remain host responsibilities.
    The checker builds its own complete pair roster from represented rows and
    certifies a common rational intercept, not a physical accumulation model.
    At most 141 source rows are admitted by the executable.
    """
    rows = _ordered(bands)
    lower: list[Fraction] = []
    upper: list[Fraction] = []
    depth_scale = math.lcm(*(row.depth.denominator for row in rows))
    for i, j in combinations(range(len(rows)), 2):
        a, b = rows[i], rows[j]
        depth = b.depth - a.depth
        lower.append(Fraction(b.lower - a.upper) / depth)
        upper.append(Fraction(b.upper - a.lower) / depth)
    actual = slope_certificate(rows)
    maximum, minimum = max(Fraction(0), *lower), min(upper)
    if actual.lower != maximum or actual.upper != minimum:
        raise ValueError("Consumer slope bounds differ from source pairs")
    if maximum <= minimum:
        for slope, intercept in (
            (maximum, actual.lower_intercept),
            (minimum, actual.upper_intercept),
        ):
            if intercept is None or any(
                not row.lower <= intercept + slope * row.depth <= row.upper
                for row in rows
            ):
                raise ValueError("Consumer endpoint intercept does not fit source rows")
    elif actual.lower_intercept is not None or actual.upper_intercept is not None:
        raise ValueError("Incompatible consumer result contains an intercept")
    scale = math.lcm(
        *(value.denominator for value in (*lower, *upper, maximum, minimum))
    )
    request = {
        "rows": [
            {
                "depthNumerator": row.depth.numerator,
                "depthDenominator": row.depth.denominator,
                "depthScaled": int(row.depth * depth_scale),
                "lower": row.lower,
                "upper": row.upper,
            }
            for row in rows
        ],
        "depthScale": depth_scale,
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
