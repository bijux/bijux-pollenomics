"""Check rational certificates and feasible real fibers independently."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.rational_fiber import (
    check_response_bound,
    check_upper_certificate,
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
    assert response(Q(1)) == Q(1, 2)
    assert response(Q(1, 2)) == Q(1, 5)
    assert same_fiber(Q(1, 2), Q(1, 2))
    assert not same_fiber(Q(1, 2), Q(1))
    with pytest.raises(ValueError):
        response(Q(-1))
    with pytest.raises(ValueError):
        response(Q(2))
