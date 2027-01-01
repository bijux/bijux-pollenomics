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


def test_dirichlet_grid_adjoint_uses_the_same_discrete_inner_product():
    from bijux_pollenomics.analysis.lra.transport_sensitivity.adjoint import (
        dirichlet_forward,
    )

    direction, receiver = (F(1), F(2)), (F(3), F(5))
    forward_direction = dirichlet_forward(direction)
    # The exact 2-node Dirichlet matrix and its transpose coincide.
    discrete_adjoint = dirichlet_forward(receiver)
    left = (
        sum((a * b for a, b in zip(receiver, forward_direction, strict=True)), F()) / 3
    )
    right = (
        sum((a * b for a, b in zip(discrete_adjoint, direction, strict=True)), F()) / 3
    )
    assert left == right == F(173, 420)


def test_random_shared_wind_coupling_has_nondegenerate_attaining_witness():
    # B=0; common random drift is −1/8 or +1/8 equiprobably, while
    # the paired alternative adds 1/8 in both worlds. Start at x=1/4.
    def psi(x):
        return 2 * min(x, 1 - x)

    paired = ((F(1, 8), F(1, 4)), (F(3, 8), F(1, 2)))
    mean_difference = sum((psi(b) - psi(a) for a, b in paired), F()) / 2
    assert mean_difference == wind_coupling_bound(F(1), F(2), F(1, 8)) == F(1, 4)
