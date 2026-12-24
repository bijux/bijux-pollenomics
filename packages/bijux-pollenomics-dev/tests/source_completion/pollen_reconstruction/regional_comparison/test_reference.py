"""Check conditional exact regional references against the maintained engine."""

from __future__ import annotations

from fractions import Fraction

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.regional_comparison.reference import (
    exact_cover,
    ratio_sensitivity_bounds,
)
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover


@pytest.mark.parametrize(
    ("counts", "ppe", "deposition"),
    [
        ([2, 1], [1.0, 1.0], [2.0, 1.0]),
        ([2, 1], [1e308, 1e308], [2.0, 1.0]),
        ([1, 1], [1e308, 1.0], [1.0, 1.0]),
        ([0, 1], [2.0, 1.0], [1.0, 1.0]),
        ([1, 2, 3], [1.0, 2.0, 3.0], [0.5, 0.75, 1.0]),
    ],
)
def test_exact_reference_matches_actual_operator(
    counts: list[int], ppe: list[float], deposition: list[float]
) -> None:
    reference = exact_cover(counts, ppe, deposition)
    actual = reveals_cover(counts, ppe, deposition, round_digits=None)
    assert sum(reference, Fraction()) == 100
    assert np.allclose(
        actual, [float(value) for value in reference], atol=1e-10, rtol=0
    )
    for observed, expected in zip(actual, reference, strict=True):
        if expected:
            assert observed > 0
            assert 0.99 <= observed / float(expected) <= 1.01


def test_permutation_and_zero_support_are_preserved() -> None:
    reference = exact_cover([0, 3, 7], [1, 2, 4], [1, 1, 2])
    reordered = exact_cover([7, 0, 3], [4, 1, 2], [2, 1, 1])
    assert reordered == (reference[2], reference[0], reference[1])
    assert reference[0] == 0
    bounds = ratio_sensitivity_bounds(reference, Fraction(1, 10))
    assert bounds[0] == (Fraction(), Fraction())
    assert all(
        low <= value <= high
        for value, (low, high) in zip(reference, bounds, strict=True)
    )


@pytest.mark.parametrize(
    ("counts", "ppe", "deposition"),
    [
        ([0, 0], [1, 1], [1, 1]),
        ([1], [1, 1], [1]),
        ([1], [0], [1]),
        ([1], [1], [float("nan")]),
        ([1.5], [1], [1]),
        ([2**53 + 1], [1], [1]),
    ],
)
def test_reference_refuses_invalid_support(
    counts: list[float], ppe: list[float], deposition: list[float]
) -> None:
    with pytest.raises(ValueError):
        exact_cover(counts, ppe, deposition)
