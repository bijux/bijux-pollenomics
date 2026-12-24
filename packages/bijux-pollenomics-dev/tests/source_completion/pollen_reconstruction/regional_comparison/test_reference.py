"""Check conditional exact regional references against the maintained engine."""

from __future__ import annotations

from fractions import Fraction
from math import exp

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.regional_comparison.reference import (
    exact_cover,
    log_weight_conditioning,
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
            assert observed == pytest.approx(float(expected), rel=1e-10, abs=0)
        else:
            assert observed == 0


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


def test_log_weight_conditioning_has_exact_half_bound() -> None:
    assert log_weight_conditioning((Fraction(50), Fraction(50))) == (
        Fraction(1, 2),
        Fraction(1, 2),
    )
    assert log_weight_conditioning((Fraction(0), Fraction(100))) == (
        Fraction(),
        Fraction(),
    )
    epsilon = 1e-6
    raised = exact_cover([1, 1], [1, 1], [exp(-epsilon), 1])
    lowered = exact_cover([1, 1], [1, 1], [exp(epsilon), 1])
    observed_derivative = (float(raised[0]) - float(lowered[0])) / (200 * epsilon)
    assert observed_derivative == pytest.approx(0.25, rel=1e-8)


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
