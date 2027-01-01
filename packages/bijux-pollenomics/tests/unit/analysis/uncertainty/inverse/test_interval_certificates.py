"""Exact controls distinguish physical ambiguity from numerical excess."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.inverse.interval_certificates import (
    enclosure_width,
    regularized_pair,
    singular_displacement,
)


def test_exact_outer_width_and_refusals() -> None:
    assert enclosure_width(Q(1, 4), Q(3, 4), Q(1, 10)) == (Q(1, 2), Q(7, 10), Q(1, 5))
    assert enclosure_width(Q(1), Q(1), Q(0)) == (Q(0), Q(0), Q(0))
    with pytest.raises(ValueError):
        enclosure_width(Q(1), Q(0), Q(0))
    with pytest.raises(ValueError):
        enclosure_width(Q(0), Q(1), Q(-1))


def test_singular_and_regular_sensitivity() -> None:
    for t in (Q(1, 2), Q(1, 10), Q(1, 100)):
        distance, data_distance = singular_displacement(t)
        assert distance / data_distance == 1 / t
    with pytest.raises(ValueError):
        singular_displacement(Q(2))


def test_penalty_breaks_observation_nullspace() -> None:
    assert 1 + 0 == 0 + 1
    x, y = regularized_pair(Q(1))
    assert (x, y) == (Q(1, 3), Q(1, 3))
    assert 2 * (x + y - 1) + 2 * x == 0
    assert 2 * (x + y - 1) + 2 * y == 0
    with pytest.raises(ValueError):
        regularized_pair(Q(0))
