"""Construct exact moment certificates for represented finite product responses."""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from typing import Any

import numpy as np


def _dot(values: Sequence[int], weights: Sequence[int]) -> int:
    return sum(value * weight for value, weight in zip(values, weights, strict=True))


def variance_request(
    response: np.ndarray[Any, Any],
    site_weights: Sequence[int],
    draw_weights: Sequence[int],
) -> dict[str, Any]:
    """Encode binary64 rows as exact dyadics and calculate exact variance sums."""
    if (
        response.dtype != np.dtype("float64")
        or response.shape != (len(site_weights), len(draw_weights))
        or not 1 <= len(site_weights) <= 512
        or not 1 <= len(draw_weights) <= 1024
        or any(type(w) is not int or w <= 0 for w in (*site_weights, *draw_weights))
        or not np.isfinite(response).all()
        or np.any((response < 0) | (response > 1))
    ):
        raise ValueError(
            "Crossed variance requires a complete bounded binary64 table and positive integer weights"
        )
    ratios = [[value.as_integer_ratio() for value in row] for row in response.tolist()]
    denominator = max(den for row in ratios for _, den in row)
    values = [[num * (denominator // den) for num, den in row] for row in ratios]
    del ratios
    a, b = sum(site_weights), sum(draw_weights)
    mass = a * b
    row_totals = [_dot(row, draw_weights) for row in values]
    column_totals = [_dot(column, site_weights) for column in zip(*values, strict=True)]
    weighted_squares = _dot(
        [_dot([v * v for v in row], draw_weights) for row in values], site_weights
    )
    grand_square = _dot(row_totals, site_weights) ** 2
    total = mass * weighted_squares - grand_square
    row = a * _dot([v * v for v in row_totals], site_weights) - grand_square
    column = b * _dot([v * v for v in column_totals], draw_weights) - grand_square
    interaction = total - row - column
    return {
        "siteWeights": list(site_weights),
        "drawWeights": list(draw_weights),
        "response": values,
        "denominator": denominator,
        # The Lean witness sums squares after multiplying each centered effect
        # by the product mass, using the same numerators as the source table.
        "moments": {
            "total": mass * total,
            "row": mass * row,
            "column": mass * column,
            "interaction": mass * interaction,
        },
    }


def certify_variance(request: dict[str, Any], checker: Path) -> dict[str, object]:
    """Run the governed checker and return exact components on the cover scale."""
    body = json.dumps(request, separators=(",", ":"), allow_nan=False).encode()
    if len(body) > 24 * 1024 * 1024:
        raise ValueError("Crossed variance certificate exceeds its checker budget")
    checked = subprocess.run(
        [str(checker)], input=body, capture_output=True, check=False, timeout=60
    )
    if checked.returncode != 0 or checked.stdout != b"accepted\n":
        raise ValueError("Crossed variance checker refused the represented response")
    mass = sum(request["siteWeights"]) * sum(request["drawWeights"])
    divisor = mass**3 * request["denominator"] ** 2
    moments = request["moments"]
    total = moments["total"]
    return {
        "row_count": len(request["siteWeights"]),
        "paired_draw_count": len(request["drawWeights"]),
        "site_weight_total": sum(request["siteWeights"]),
        "pair_weight_total": sum(request["drawWeights"]),
        "response_dyadic_denominator": request["denominator"],
        "certificate_sha256": sha256(body).hexdigest(),
        "variance": {
            name: str(Fraction(value, divisor)) for name, value in moments.items()
        },
        "within_site_roster_variance": str(
            Fraction(moments["column"] + moments["interaction"], divisor)
        ),
        "percent_of_total": {
            name: str(Fraction(100 * value, total)) if total else None
            for name, value in moments.items()
            if name != "total"
        },
    }
