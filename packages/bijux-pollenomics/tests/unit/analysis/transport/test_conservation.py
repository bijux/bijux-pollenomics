"""Exact signed boundary and storage controls for a synthetic transport field."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.transport.conservation import affine_balance


def test_signed_flux_and_storage() -> None:
    for t in (Q(0), Q(1, 2), Q(9)):
        mass, rate, left, right, deposition, supply = affine_balance(t)
        # Midpoint integration is exact for the declared affine concentration and source.
        assert mass == 1 + t + Q(1, 2)
        assert supply == 2 + t + Q(1, 2)
        assert (left, right) == (Q(1), Q(-1))
        assert rate + left + right + deposition == supply
        assert deposition == mass


def test_invalid_time() -> None:
    with pytest.raises(ValueError):
        affine_balance(Q(-1))
