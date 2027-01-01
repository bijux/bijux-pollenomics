from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.transport_sensitivity.adjoint import (
    adjoint,
    forward,
    response,
    wind_coupling_bound,
)


def test_transpose_and_independent_forward_perturbation():
    source, perturbation, receiver = (F(3), F(1)), (F(1), F(1)), (F(1), F(2))
    p = adjoint(receiver)
    delta = response(
        tuple(a + b for a, b in zip(source, perturbation, strict=True)), receiver
    ) - response(source, receiver)
    assert p == (F(1, 2), F(3, 2))
    assert (
        delta == sum((a * b for a, b in zip(p, perturbation, strict=True)), F()) == F(2)
    )
    wrong = forward(receiver)
    assert sum((a * b for a, b in zip(wrong, perturbation, strict=True)), F()) != delta


def test_bounded_drift_and_shared_wind_control():
    # D=0, X(0)=0, drift 0 versus 1/4 and ψ(x)=2 min(x,1−x).
    observed_difference = F(1, 2) - F(0)
    assert observed_difference == wind_coupling_bound(F(1), F(2), F(1, 4))
    assert wind_coupling_bound(F(3), F(2), F(1, 4)) == F(3, 2)
    assert wind_coupling_bound(F(3), F(2), F(0)) == 0
    with pytest.raises(ValueError):
        wind_coupling_bound(F(3), F(2), None)
    with pytest.raises(ValueError):
        wind_coupling_bound(F(-1), F(2), F(1))
