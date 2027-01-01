"""Exact finite-network and diagonal-mode identification controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.spectral.receiver_moments import (
    minimax_squared_error,
)


def test_projection_minimax_with_attaining_opposite_null_fields() -> None:
    target = (F(1), F(0), F(1))
    assert minimax_squared_error(target, (0, 1), F(1)) == 1
    plus = (F(0), F(0), F(1))
    minus = tuple(-v for v in plus)
    assert plus[:2] == minus[:2] == (0, 0)
    assert sum(a * b for a, b in zip(target, plus, strict=True)) == 1
    assert sum(a * b for a, b in zip(target, minus, strict=True)) == -1


def test_zero_radius_observed_target_and_missing_axis() -> None:
    assert minimax_squared_error((F(2), F(0)), (0,), F(3)) == 0
    assert minimax_squared_error((F(0), F(2)), (0,), F(3)) == 36
    assert minimax_squared_error((F(0), F(2)), (0,), F(0)) == 0
    with pytest.raises(ValueError):
        minimax_squared_error((F(1),), (0, 0), F(1))
    with pytest.raises(ValueError):
        minimax_squared_error((F(1),), (1,), F(1))
    with pytest.raises(ValueError):
        minimax_squared_error((F(1),), (0,), F(-1))
