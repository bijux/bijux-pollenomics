"""Tests of shared and independent finite uncertainty couplings."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.coupled_variance import (
    Atom,
    conditional_variance_components,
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


def test_joint_conditional_decomposition_retains_correlated_input() -> None:
    law = (
        Atom(F(0), F(0), F(1, 4)),
        Atom(F(0), F(1), F(1, 4)),
        Atom(F(1), F(3), F(1, 2)),
    )
    within, between = conditional_variance_components(law)
    mean = sum((a.mass * a.second for a in law), F(0))
    total = sum((a.mass * (a.second - mean) ** 2 for a in law), F(0))
    assert (within, between, total) == (F(1, 8), F(25, 16), F(27, 16))
    assert within + between == total


def test_shared_error_is_not_two_independent_errors() -> None:
    shared = (Atom(F(0), F(0), F(1, 2)), Atom(F(1), F(2), F(1, 2)))
    independent = (
        Atom(F(0), F(0), F(1, 4)),
        Atom(F(0), F(1), F(1, 4)),
        Atom(F(1), F(1), F(1, 4)),
        Atom(F(1), F(2), F(1, 4)),
    )
    assert sum(conditional_variance_components(shared), F(0)) == 1
    assert sum(conditional_variance_components(independent), F(0)) == F(1, 2)
    assert conditional_variance_components(
        shared + (Atom(F(2), F(999), F(0)),)
    ) == conditional_variance_components(shared)
    with pytest.raises(ValueError):
        conditional_variance_components((Atom(F(1), F(2), F(0)),))
