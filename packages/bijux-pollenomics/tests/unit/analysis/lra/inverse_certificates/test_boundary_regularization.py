from fractions import Fraction as Q
from math import log

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.boundary_regularization import (
    comparison_svg,
    h1_step,
    noise_within,
    transition_width,
    tv_two_cell,
)


def test_h1_width_and_centered_boundary() -> None:
    a = 0.25
    assert h1_step(0, a) == 0.5
    assert h1_step(-0.5 * log(5), a) == pytest.approx(0.1)
    assert h1_step(0.5 * log(5), a) == pytest.approx(0.9)
    assert transition_width(a) == pytest.approx(log(5))
    assert "polyline" in comparison_svg()


def test_tv_piecewise_constant_and_error_bound() -> None:
    truth = (Q(0), Q(1))
    y = (Q(1, 4), Q(3, 4))
    u = tv_two_cell(y, Q(1, 8))
    assert u == (Q(3, 8), Q(5, 8))
    assert noise_within(truth, y, Q(1, 2))
    error_squared = sum((a - b) ** 2 for a, b in zip(u, truth, strict=True))
    assert error_squared <= (Q(1, 2) + 2 * Q(1, 8)) ** 2
    assert tv_two_cell((Q(1, 2), Q(1, 2)), Q(1, 8)) == (Q(1, 2), Q(1, 2))
    assert not noise_within(truth, y, Q(1, 4))


def test_noninjective_operator_and_bad_inputs() -> None:
    # H=0 maps both constant states to the same observation.
    assert 0 * Q(0) == 0 * Q(1)
    with pytest.raises(ValueError):
        tv_two_cell((Q(0), Q(1)), Q(-1))
    with pytest.raises(ValueError):
        h1_step(0, 0)
