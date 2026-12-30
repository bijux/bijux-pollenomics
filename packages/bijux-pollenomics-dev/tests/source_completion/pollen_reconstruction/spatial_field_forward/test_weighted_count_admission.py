"""Verify source-derived score evidence against the existing outer enclosure."""

from fractions import Fraction
import math

import pytest

from bijux_pollenomics.analysis.lra_validation.composition_admission import (
    admit_weighted_counts,
)
from bijux_pollenomics.analysis.lra_validation.contracts import ValidationRefusal
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
    scoring,
)


def test_weighted_reference_and_represented_score_share_an_outer_enclosure() -> None:
    counts = {"one": {"a": 1, "b": 2}, "two": {"a": 2, "b": 1}}
    weights = {"one": 1.0, "two": 0.5}
    represented = {
        "a": ((1 / 3) + (2 / 3) * 0.5) / 1.5,
        "b": ((2 / 3) + (1 / 3) * 0.5) / 1.5,
    }
    admitted = admit_weighted_counts(represented, counts=counts, weights=weights)
    reference = dict(admitted.reference)
    assert sum(reference.values(), Fraction()) == 1
    bounds = []
    nominal = []
    for key in ("a", "b"):
        exact = reference[key]
        rounded = float(exact)
        low = min(represented[key], rounded)
        high = max(represented[key], rounded)
        if Fraction.from_float(low) > exact:
            low = math.nextafter(low, -math.inf)
        if Fraction.from_float(high) < exact:
            high = math.nextafter(high, math.inf)
        bounds.append([low, high])
        nominal.append(rounded)
    observed = [0.25, 0.75]
    ranges = scoring.metric_ranges(bounds, observed)
    for vector in ([represented["a"], represented["b"]], nominal):
        for name, value in scoring.metrics(vector, observed).items():
            assert ranges[name][0] <= value <= ranges[name][1]
    altered = {"one": {"a": 2, "b": 2}, "two": counts["two"]}
    with pytest.raises(ValidationRefusal, match="construction"):
        admit_weighted_counts(represented, counts=altered, weights=weights)
