"""Exact controls for differential inclusion sensitivity."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.genetics.selection_bounds import selection_bounds


def test_selected_half_allows_third_to_two_thirds() -> None:
    lo, hi = selection_bounds(F(1, 2), F(1, 2), F(2))
    assert (lo.population, hi.population) == (F(1, 3), F(2, 3))
    for witness in (lo, hi):
        p = witness.population
        selected = (
            p
            * witness.inclusion_one
            / (p * witness.inclusion_one + (1 - p) * witness.inclusion_zero)
        )
        assert selected == F(1, 2)
        assert 0 < witness.inclusion_zero <= 1
        assert 0 < witness.inclusion_one <= 1


def test_boundaries_and_unknown_or_invalid_ratio() -> None:
    assert selection_bounds(F(0), F(1), F(2))[0].population == 0
    assert selection_bounds(F(1), F(1), F(2))[1].population == 1
    with pytest.raises(ValueError):
        selection_bounds(F(1, 2), F(0), F(1))
    with pytest.raises(ValueError):
        selection_bounds(F(1, 2), F(2), F(1))
