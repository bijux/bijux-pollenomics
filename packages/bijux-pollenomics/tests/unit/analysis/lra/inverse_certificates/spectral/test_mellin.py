"""Conditional Mellin multipliers and positive-measure null-mode support."""

from fractions import Fraction as F
from math import isclose

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.spectral.mellin import (
    exponential_multiplier,
    overlaps,
    truncated_exponential_transform,
)


def test_nonzero_multiplier_and_decreasing_mode_gain() -> None:
    assert [exponential_multiplier(F(n)) for n in range(4)] == [
        F(2),
        F(1),
        F(2, 5),
        F(1, 5),
    ]
    assert all(exponential_multiplier(F(n)) > 0 for n in range(-10, 11))
    assert exponential_multiplier(F(1000)) < F(1, 100000)


def test_truncated_integral_has_a_valid_tail_bound() -> None:
    for frequency in (F(0), F(1, 2), F(3), F(-5)):
        value, bound = truncated_exponential_transform(float(frequency), 12)
        assert abs(value - float(exponential_multiplier(frequency))) <= bound + 2e-15
    assert isclose(truncated_exponential_transform(0, 0)[0], 0)
    with pytest.raises(ValueError):
        truncated_exponential_transform(float("nan"), 1)
    with pytest.raises(ValueError):
        truncated_exponential_transform(0, -1)


def test_null_mode_requires_positive_measure_overlap() -> None:
    # A declared zero multiplier band [0,1] and an admitted source transform
    # supported on it yield a nonzero spectral null mode.
    assert overlaps((F(0), F(1)), (F(1, 2), F(2)))
    assert not overlaps((F(0), F(1)), (F(1), F(2)))
    with pytest.raises(ValueError):
        overlaps((F(1), F(1)), (F(0), F(2)))
