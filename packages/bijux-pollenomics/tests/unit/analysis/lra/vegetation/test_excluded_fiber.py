from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.vegetation.excluded_fiber import endpoints


def test_joint_fiber_bounds_and_invariant_total():
    low, high = endpoints(Q(1, 2))
    assert low == (Q(0), Q(1, 2), Q(1, 2))
    assert high == (Q(1, 2), Q(1, 2), Q(0))
    for c in (low, high):
        assert sum(c) == 1 and (c[0] + c[2], c[1]) == (Q(1, 2), Q(1, 2))
    assert low[0] != high[0] and low[0] + low[2] == high[0] + high[2]


def test_active_boundary_and_outside_support():
    assert endpoints(Q(0)) == ((Q(0), Q(1), Q(0)),) * 2
    with pytest.raises(ValueError):
        endpoints(Q(-1, 2))
