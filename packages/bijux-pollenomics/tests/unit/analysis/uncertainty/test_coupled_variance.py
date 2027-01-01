"""Tests of shared and independent finite uncertainty couplings."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.coupled_variance import (
    Atom,
    contrast_variance,
    coupling_extrema,
)


def test_shared_and_independent_pairings_have_distinct_contrast_variance() -> None:
    shared = (Atom(F(0), F(0), F(1, 2)), Atom(F(1), F(1), F(1, 2)))
    independent = tuple(Atom(F(x), F(y), F(1, 4)) for x in (0, 1) for y in (0, 1))
    opposite = (Atom(F(0), F(1), F(1, 2)), Atom(F(1), F(0), F(1, 2)))
    assert contrast_variance(shared) == 0
    assert contrast_variance(independent) == F(1, 2)
    assert contrast_variance(opposite) == 1
    assert coupling_extrema((shared, independent, opposite)) == (F(0), F(1))


def test_rejects_invalid_mass_or_changed_marginals() -> None:
    with pytest.raises(ValueError):
        contrast_variance((Atom(F(0), F(0), F(1, 2)),))
    with pytest.raises(ValueError):
        coupling_extrema(())
    with pytest.raises(ValueError, match="marginals"):
        coupling_extrema(((Atom(F(0), F(0), F(1)),), (Atom(F(1), F(0), F(1)),)))
