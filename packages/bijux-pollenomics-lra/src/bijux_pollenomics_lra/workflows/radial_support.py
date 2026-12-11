"""Inspect caller-declared scalar radial support before paired reconstruction."""

from __future__ import annotations

from dataclasses import asdict
from fractions import Fraction

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.spatial_support import RadialSupportContract
from bijux_pollenomics_lra.reconstruction.ring_geometry import (
    _exact_radius,
    _validate_source_radii,
)


def analyze_radial_support(
    contract: RadialSupportContract,
    rings: pd.DataFrame,
    *,
    shore: float,
    cutoff: float,
    local_count: int,
) -> dict[str, object]:
    """Check ordered scalar intervals and report gaps and overrun before models run."""
    if type(rings) is not pd.DataFrame or not {"inner", "outer", "mean"} <= set(
        rings.columns
    ):
        raise ValidationError("Radial support requires explicit ring geometry")
    _validate_source_radii(rings, contiguous_shore=None)
    lower = [_exact_radius(value) for value in rings["inner"]]
    upper = [_exact_radius(value) for value in rings["outer"]]
    for value in (*lower, *upper):
        try:
            converted = float(value)
        except OverflowError as error:
            raise ValidationError(
                "Radial support bounds must be exactly representable as binary64"
            ) from error
        if not np.isfinite(converted) or Fraction.from_float(converted) != value:
            raise ValidationError(
                "Radial support bounds must be exactly representable as binary64"
            )
    start = _exact_radius(shore)
    end = _exact_radius(cutoff)
    if (
        not lower
        or lower[0] != start
        or not 0 < local_count < len(lower)
        or end <= start
    ):
        raise ValidationError(
            "Radial comparison requires rings from the local shore and a remaining regional ring"
        )
    gaps: list[tuple[Fraction, Fraction]] = []
    overrun: list[tuple[Fraction, Fraction]] = []
    cursor = start
    for low, high in zip(lower, upper, strict=True):
        if cursor < end and low > cursor:
            gaps.append((cursor, min(low, end)))
        if high > end:
            overrun.append((max(low, end), high))
        cursor = high
    if cursor < end:
        gaps.append((cursor, end))
    if contract.mode == "matched-radii-v1" and (gaps or overrun or upper[-1] != end):
        raise ValidationError(
            "Matched radial support has uncovered intervals or extends beyond cutoff",
            reason_code="incompatible_radial_support",
        )
    return {
        "contract": asdict(contract),
        "scope": "scalar radii only; origin identity does not prove geographic overlap or physical kernel completeness",
        "local_boundary_m": float(start),
        "regional_cutoff_m": float(end),
        "evaluated_ring_count": local_count,
        "rings": [
            {
                "inner_m": float(low),
                "outer_m": float(high),
                "ring_index": i + 1,
                "within_max_ring": i < local_count,
            }
            for i, (low, high) in enumerate(zip(lower, upper, strict=True))
        ],
        "per_output_partitions": [
            {
                "output_ring_index": i + 1,
                "local_ring_index_range_inclusive": [1, i + 1],
                "regional_ring_index_range_inclusive": [i + 2, len(lower)],
            }
            for i in range(local_count)
        ],
        "uncovered_intervals_m": [[float(low), float(high)] for low, high in gaps],
        "beyond_cutoff_intervals_m": [
            [float(low), float(high)] for low, high in overrun
        ],
    }
