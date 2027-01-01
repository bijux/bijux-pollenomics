from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.vegetation.boundary_reassignment import reassignment


def test_disjoint_attains_bound_and_identical_has_no_change():
    assert reassignment((10, 0), (0, 5)) == (Q(1, 3), Q(1, 3))
    assert reassignment((10, 0), (5, 0)) == (Q(0), Q(1, 3))
    assert reassignment((2, 3), (0, 0)) == (Q(0), Q(0))


def test_empty_retained_window_and_invalid_count_are_refused():
    with pytest.raises(ValueError):
        reassignment((0, 0), (1, 0))
    with pytest.raises(ValueError):
        reassignment((1, 0), (Q(1, 2), 0))
