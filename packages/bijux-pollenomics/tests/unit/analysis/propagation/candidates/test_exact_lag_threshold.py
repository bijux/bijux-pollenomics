"""Compare represented lag endpoints before display rounding."""

import math

from bijux_pollenomics.analysis.propagation.candidates import (
    classify_candidate_propagation,
)
from bijux_pollenomics.core.temporal_semantics import canonical_bp_interval


def test_represented_lag_compares_before_rounded_subtraction() -> None:
    source = canonical_bp_interval(101, 101)
    for target_age, expected in (
        (math.nextafter(1.0, 0.0), "excluded_temporal_too_large"),
        (1.0, "definite_candidate"),
        (math.nextafter(1.0, math.inf), "definite_candidate"),
    ):
        result = classify_candidate_propagation(
            distance_km_unrounded=2,
            source_interval=source,
            target_interval=canonical_bp_interval(target_age, target_age),
        )
        assert result.candidate_status == expected
        assert result.minimum_lag_years == 100.0  # Display is binary64-rounded.
