from fractions import Fraction as Q
from math import pi, sin, sqrt

import pytest

from bijux_pollenomics.analysis.chronology.spectral.time_warp import (
    affine_depth_frequency,
    instantaneous_frequency,
    warped_time,
)


def test_affine_scaling_and_nonlinear_frequency() -> None:
    assert affine_depth_frequency(Q(3), Q(2)) == 6
    assert [instantaneous_frequency(Q(x)) for x in (0, 1)] == [Q(2), Q(2, 3)]
    assert warped_time(Q(0)) == 0 and warped_time(Q(1)) == 1
    for d in (Q(0), Q(1, 4), Q(1, 2), Q(1)):
        t = float(warped_time(d))
        inverse = (-1 + sqrt(1 + 8 * t)) / 2
        assert sin(2 * pi * inverse) == pytest.approx(sin(2 * pi * float(d)))


def test_fixed_sample_distinguishes_specific_depth_frequencies() -> None:
    assert sin(2 * pi * 0.25) - sin(4 * pi * 0.25) == pytest.approx(1)
    with pytest.raises(ValueError):
        warped_time(Q(2))
    with pytest.raises(ValueError):
        affine_depth_frequency(Q(1), Q(0))
