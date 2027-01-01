from fractions import Fraction as Q
from math import cos, pi, sin

import pytest

from bijux_pollenomics.analysis.lra.vegetation.homogenization import (
    normalized_response_offset_coefficient,
    varying_kernel_gap,
)


def test_smooth_receiver_exact_coefficient_and_numerical_crosscheck():
    for n in (1, 2, 5):
        assert normalized_response_offset_coefficient(n) == Q(-1, 12 * n)
        # Antiderivative of x sin(2π n x), independently evaluated at endpoints.
        primitive_end = (
            -cos(2 * pi * n) / (2 * pi * n) + sin(2 * pi * n) / (2 * pi * n) ** 2
        )
        assert primitive_end / 6 == pytest.approx(
            float(normalized_response_offset_coefficient(n)) / pi
        )
    assert varying_kernel_gap() == Q(1, 8)


def test_undefined_resolution_is_refused():
    for n in (0, -1, True):
        with pytest.raises(ValueError):
            normalized_response_offset_coefficient(n)
