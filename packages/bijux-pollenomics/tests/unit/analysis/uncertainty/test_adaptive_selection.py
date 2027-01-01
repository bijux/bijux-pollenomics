"""Adaptive inclusion against exhaustive finite paths."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.adaptive_selection import two_unit_inclusion
from bijux_pollenomics.analysis.uncertainty.preferential_selection import (
    inverse_inclusion_mean,
)


def test_adaptive_inclusion_and_weighted_mean() -> None:
    pi = two_unit_inclusion((F(1), F(0)))
    assert pi == (F(1, 2), F(1))
    frame = ("one", "two")
    probabilities = tuple(zip(frame, pi, strict=True))
    both = (("one", F(0)), ("two", F(1)))
    only_two = (("two", F(1)),)
    expected = (
        inverse_inclusion_mean(frame, both, probabilities)
        + inverse_inclusion_mean(frame, only_two, probabilities)
    ) / 2
    assert expected == F(1, 2)
    assert (F(1, 2) + 1) / 2 == F(3, 4)


def test_no_followup_and_invalid_design() -> None:
    assert two_unit_inclusion((F(0), F(0))) == (F(1, 2), F(1, 2))
    assert two_unit_inclusion((F(1), F(1))) == (F(1), F(1))
    with pytest.raises(ValueError):
        two_unit_inclusion((F(-1), F(1)))
    with pytest.raises(ValueError):
        two_unit_inclusion((F(1), F(2)))
