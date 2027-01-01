from fractions import Fraction as Q
from math import sqrt

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.kpp_wave import (
    explicit_wave,
    speed_squared_bounds,
)


def test_joint_exact_speed_bounds_and_equal_speed_parameters() -> None:
    assert speed_squared_bounds(((Q(1), Q(4)), (Q(4), Q(1)))) == (Q(16), Q(16))
    assert speed_squared_bounds(((Q(1), Q(1)), (Q(3), Q(2)))) == (Q(4), Q(24))
    assert Q(16) / (4 * Q(4)) == 1


def test_explicit_wave_ode_and_limits() -> None:
    assert explicit_wave(0, 1, 1, 1) == pytest.approx(0.25)
    assert explicit_wave(-1000, 1, 1, 1) == pytest.approx(1)
    assert explicit_wave(1000, 1, 1, 1) == pytest.approx(0)
    a = 1 / sqrt(6)
    c = 5 / sqrt(6)
    assert a * a / 8 - c * a / 4 + (1 / 4) * (3 / 4) == pytest.approx(0, abs=1e-14)
    assert c > 2


def test_invalid_or_non_kpp_models_are_refused() -> None:
    with pytest.raises(ValueError):
        speed_squared_bounds(())
    with pytest.raises(ValueError):
        speed_squared_bounds(((Q(0), Q(1)),))
    with pytest.raises(ValueError):
        speed_squared_bounds(((Q(1), Q(1)),), reaction="allee")
    with pytest.raises(ValueError):
        explicit_wave(0, 1, -1, 1)
