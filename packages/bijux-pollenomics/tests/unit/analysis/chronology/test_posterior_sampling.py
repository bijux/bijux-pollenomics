"""Chronology mixtures and observation intensity remain distinct."""

from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics.analysis.chronology.posterior_sampling import (
    conditional_mark_probability,
    inverse_intensity_target,
    window_count,
)


def test_mean_chronology_does_not_preserve_nonlinear_window_summary() -> None:
    first = (F(0), F(4), F(10))
    second = (F(0), F(6), F(10))
    mean = tuple((a + b) / 2 for a, b in zip(first, second, strict=True))
    lower, upper = F(9, 2), F(11, 2)
    posterior_mean = F(
        window_count(first, lower, upper) + window_count(second, lower, upper), 2
    )
    assert posterior_mean == 0
    assert window_count(mean, lower, upper) == 1
    with pytest.raises(ValueError):
        window_count((F(0), F(0)), lower, upper)


def test_intensity_and_mark_selection_are_distinct() -> None:
    intensities = (F(1, 4), F(3, 4))
    assert tuple(x / sum(intensities) for x in intensities) == intensities
    for selection in intensities:
        assert conditional_mark_probability(F(1, 2), selection, selection) == F(1, 2)
    expected = F(0)
    for n1, n2, m1, m2 in product((0, 1), repeat=4):
        outcome_probability = (
            (intensities[0] if n1 else 1 - intensities[0])
            * (intensities[1] if n2 else 1 - intensities[1])
            * F(1, 4)
        )
        weighted = (F(n1 * m1) / intensities[0] + F(n2 * m2) / intensities[1]) / 2
        expected += outcome_probability * weighted
    assert (
        expected == inverse_intensity_target(intensities, (F(1, 2), F(1, 2))) == F(1, 2)
    )
    assert conditional_mark_probability(F(1, 2), F(1), F(1, 2)) == F(2, 3)
    with pytest.raises(ValueError, match="positive intensities"):
        inverse_intensity_target((F(1), F(0)), (F(1, 2), F(1, 2)))
    with pytest.raises(ValueError, match="zero observation support"):
        conditional_mark_probability(F(1, 2), F(0), F(0))
    with pytest.raises(ValueError):
        conditional_mark_probability(F(2), F(1), F(1))
