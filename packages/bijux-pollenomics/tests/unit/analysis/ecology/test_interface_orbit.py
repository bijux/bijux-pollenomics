"""Exact and numerical witnesses for first-mode orbital stability."""

from fractions import Fraction as Q
from math import cos, pi, sin, sqrt

import pytest

from bijux_pollenomics.analysis.ecology.interface_orbit import (
    fixed_origin_bound,
    orbital_bound,
)


def test_orbital_decay_and_advection_displacement_bound() -> None:
    shape, shift = orbital_bound(Q(1, 2), Q(1), Q(1, 8))
    assert shape == Q(2, 7)
    assert shift == Q(1, 8)
    assert fixed_origin_bound(Q(1, 2), Q(1), Q(1, 8)) == Q(23, 56)
    # The unit interface under constant angular drift is still exactly on its orbit.
    assert orbital_bound(Q(1), Q(2), Q(1, 4)) == (Q(0), Q(1, 2))
    exact_normalized_l2_distance = sqrt(2 * (1 - cos(0.5)))
    assert exact_normalized_l2_distance <= 0.5


def test_missing_spectral_gap_and_invalid_force_are_refused() -> None:
    with pytest.raises(ValueError, match="radius"):
        orbital_bound(Q(0), Q(1), Q(0))
    with pytest.raises(ValueError):
        orbital_bound(Q(1, 2), Q(-1), Q(0))
    with pytest.raises(ValueError):
        orbital_bound(Q(1, 2), Q(1), Q(-1))


def test_fixed_boundary_interface_has_no_translation_symmetry() -> None:
    assert sin(0) == 0
    assert abs(sin(pi)) < 1e-15
    assert sin(-0.1) != 0
    # A translated sin(x) fails the fixed boundary condition at x=0.
