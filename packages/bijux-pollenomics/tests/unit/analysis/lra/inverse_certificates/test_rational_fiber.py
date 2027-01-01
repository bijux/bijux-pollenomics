"""Check rational certificates and feasible real fibers independently."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.rational_fiber import (
    check_response_bound,
    check_upper_certificate,
    require_rational_model,
    response,
    same_fiber,
)


def test_certificate_and_corruption() -> None:
    assert check_response_bound(Q(5, 4))
    assert not check_response_bound(Q(1))
    assert check_upper_certificate(Q(1), Q(1))
    assert not check_upper_certificate(Q(1), Q(2))
    assert not check_upper_certificate(Q(-1), Q(-1))
    for x in (Q(0), Q(1, 2), Q(1)):
        assert 1 - x == (1 - x) ** 2 + x * (1 - x)
        assert Q(1, 4) - x * x == Q(5, 4) * (Q(1, 5) - Q(4, 5) * x * x)


def test_real_fiber_and_physical_boundaries() -> None:
    require_rational_model("synthetic_squared_fraction")
    with pytest.raises(ValueError, match="not certified"):
        require_rational_model("transcendental_dispersal_kernel")
    with pytest.raises(ValueError, match="not certified"):
        response(Q(1, 2), model="transcendental_dispersal_kernel")
    assert response(Q(1)) == Q(1, 2)
    assert response(Q(1, 2)) == Q(1, 5)
    assert same_fiber(Q(1, 2), Q(1, 2))
    assert not same_fiber(Q(1, 2), Q(1))
    with pytest.raises(ValueError):
        response(Q(-1))
    with pytest.raises(ValueError):
        response(Q(2))

    # With a separately observed z=0, the real zero-dimensional fiber is (1, 0).
    algebraic_roots = (Q(-1), Q(1))
    admitted = [
        (x, Q(0)) for x in algebraic_roots if 0 <= x <= 1 and response(x) == Q(1, 2)
    ]
    assert admitted == [(Q(1), Q(0))]
