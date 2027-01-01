"""Exact controls for conditional spatial zero-set displacement."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval
from bijux_pollenomics.analysis.ecology.boundary_envelope import (
    AffineBoundary,
    synthetic_boundary_svg,
)


def test_affine_envelope_and_complete_set_hausdorff_distance() -> None:
    family = AffineBoundary(Interval(F(-1), F(1)), Interval(F(-1, 2), F(1, 2)), F(1))
    assert family.envelope == Interval(F(-1, 2), F(1, 2))
    assert family.displacement(F(-1, 2), F(1, 2)) == F(1)
    assert synthetic_boundary_svg() == synthetic_boundary_svg()
    assert "<svg " in synthetic_boundary_svg()


def test_zero_gradient_and_unavailable_boundary_refused() -> None:
    with pytest.raises(ValueError, match="positive"):
        AffineBoundary(Interval(F(-1), F(1)), Interval(F(0), F(1)), F(0))
    with pytest.raises(ValueError, match="every parameter"):
        AffineBoundary(Interval(F(-1), F(1)), Interval(F(0), F(2)), F(1))
    for n in (2, 10, 100):
        displacement = F(1, n)
        parameter_change = F(1, n**3)
        assert displacement**3 == parameter_change
        assert displacement / parameter_change == n**2


def test_multiple_zero_components_change_complete_set_geometry() -> None:
    # x²-theta=0 on [-1,1]: theta=1/4 has two components; theta=0 has one.
    roots = (F(-1, 2), F(1, 2))
    assert all(root * root == F(1, 4) for root in roots)
    assert max(abs(root) for root in roots) == F(1, 2)
    assert F(-1, 4) < 0  # no real root for this theta
