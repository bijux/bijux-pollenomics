"""Independent exact tests for conditional sampler bounds."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.sampling.finite_convergence import (
    binary_chain,
    burn_in,
    coupling_bounds,
    coupling_contraction_bound,
    uniform_dyadic_w1,
)


def test_binary_chain_mixing_and_excluded_failures() -> None:
    assert binary_chain(Q(1, 4), Q(1, 4)) == (Q(1, 2), Q(1, 2))
    assert burn_in(Q(1, 4), Q(1, 4), Q(1, 8)) == 3
    assert burn_in(Q(1, 1000), Q(1, 1000), Q(1, 8)) > 1000
    with pytest.raises(ValueError):
        binary_chain(Q(0), Q(1, 2))
    with pytest.raises(ValueError):
        binary_chain(Q(1), Q(1))
    with pytest.raises(ValueError, match="budget"):
        burn_in(Q(1, 1000), Q(1, 1000), Q(1, 8), 10)


def test_coupling_tv_and_normalization() -> None:
    assert coupling_bounds((Q(1, 2), Q(1, 4), Q(0), Q(1, 4))) == (Q(1, 4), Q(1, 4))
    assert coupling_bounds((Q(0), Q(1, 2), Q(1, 2), Q(0))) == (Q(0), Q(1))
    with pytest.raises(ValueError):
        coupling_bounds((Q(1), Q(1), Q(0), Q(0)))


def test_dyadic_iteration_and_wrong_kernel() -> None:
    assert uniform_dyadic_w1(0) == Q(1, 2)
    assert uniform_dyadic_w1(4) == Q(1, 32)
    for n in range(7):
        cells = 2**n
        # Integrate the linear transport distance over every equal-width cell.
        integral = sum((Q(1, cells) * Q(1, 2 * cells) for _ in range(cells)), Q(0))
        assert uniform_dyadic_w1(n) == integral
        assert uniform_dyadic_w1(n) <= coupling_contraction_bound(Q(1, 2), n, Q(1))
    with pytest.raises(ValueError, match="strict contraction"):
        coupling_contraction_bound(Q(1), 4, Q(1))
    with pytest.raises(ValueError):
        uniform_dyadic_w1(-1)
