"""Exact variational certificates for a toy habitat barrier."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.ecology.barrier_certificate import barrier_certificate


def test_barrier_extinction_and_transmission_sufficient_controls() -> None:
    assert barrier_certificate(Q(1, 2), Q(1, 2), Q(5), Q(1)) == ("persistence", Q(4))
    assert barrier_certificate(Q(1, 2), Q(1, 2), Q(1), Q(1)) == (
        "critical_extinction",
        Q(0),
    )
    assert barrier_certificate(Q(1, 8), Q(7, 8), Q(5), Q(1)) == (
        "extinction",
        Q(39, 64),
    )
    assert barrier_certificate(Q(1, 4), Q(1, 2), Q(5), Q(1)) == ("persistence", Q(1))
    # Equality in the sufficient energy test is not a claimed physical threshold.
    assert barrier_certificate(Q(1, 5), Q(4, 5), Q(5), Q(1)) == ("unresolved", Q(0))


def test_invalid_domain_and_nonnegative_barrier_refused() -> None:
    with pytest.raises(ValueError):
        barrier_certificate(Q(3, 4), Q(1, 2), Q(5), Q(1))
    with pytest.raises(ValueError):
        barrier_certificate(Q(1, 4), Q(1, 2), Q(5), Q(0))

    with pytest.raises(ValueError):
        barrier_certificate(Q(0), Q(1, 2), Q(5), Q(1))
    with pytest.raises(ValueError):
        barrier_certificate(Q(1, 2), Q(1), Q(5), Q(1))
