"""Exact synthetic controls for conditional transport sensitivity."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.transport_sensitivity.parameter_bounds import (
    Contribution,
    finite_endpoint_bound,
    verify_exponential_toy,
)


def test_finite_exact_sum_and_constant_family() -> None:
    terms = (
        Contribution("constant", Q(2), Q(2), Q(0)),
        Contribution("changing", Q(1), Q(1, 2), Q(3, 4)),
    )
    result = finite_endpoint_bound(terms)
    assert result.change == -Q(1, 2)
    assert result.absolute_change_bound == Q(3, 4)
    assert abs(result.change) <= result.absolute_change_bound


def test_positive_exponential_toy_and_refusals() -> None:
    result = verify_exponential_toy(
        Q(1), Q(1, 2), profile="base-two-decay-on-unit-interval"
    )
    assert result.change == -Q(1, 2)
    assert result.absolute_change_bound == Q(3, 4)
    # The model's exact endpoint ratio is 2^-1, equal to exp(-ln 2).
    assert Q(1, 2) / Q(1) == Q(1, 2)
    with pytest.raises(ValueError, match="profile"):
        verify_exponential_toy(Q(1), Q(0), profile="base-two-decay-on-unit-interval")
    with pytest.raises(ValueError, match="profile"):
        verify_exponential_toy(Q(1), Q(1, 2), profile="uncertified")

    # Positive endpoints alone do not establish positivity between them.
    def interior_zero(v: Q) -> Q:
        return (1 - 2 * v) ** 2 * (1 - v / 2)

    assert (interior_zero(Q(0)), interior_zero(Q(1)), interior_zero(Q(1, 2))) == (
        Q(1),
        Q(1, 2),
        Q(0),
    )
    with pytest.raises(ValueError, match="profile"):
        verify_exponential_toy(
            interior_zero(Q(0)),
            interior_zero(Q(1)),
            profile="unqualified-interior-zero",
        )
    # The same endpoints with the declared toy tag yield the same conditional
    # result: this endpoint API cannot detect the different interior function.
    assert (
        verify_exponential_toy(
            interior_zero(Q(0)),
            interior_zero(Q(1)),
            profile="base-two-decay-on-unit-interval",
        )
        == result
    )


def test_exact_reciprocal_chord_controls() -> None:
    for x in (Q(0), Q(1, 4), Q(1, 2), Q(3, 4), Q(1)):
        margin = 1 - x / 2 - 1 / (1 + x)
        assert margin == x * (1 - x) / (2 * (1 + x)) >= 0


@pytest.mark.parametrize(
    "terms",
    [
        (Contribution("a", Q(1), Q(0), Q(1, 2)),),
        (Contribution("a", Q(1), Q(1), Q(-1)),),
        (Contribution("a", Q(1), Q(1), Q(0)), Contribution("a", Q(1), Q(1), Q(0))),
    ],
)
def test_refuses_unsupported_component_bounds(terms: tuple[Contribution, ...]) -> None:
    with pytest.raises(ValueError):
        finite_endpoint_bound(terms)


def test_shrinking_source_domain_lacks_uniform_integral_control() -> None:
    # k_n(x)=n*1_(0,1/n)(x) tends to zero for each fixed x>0,
    # but its integral is one. The general no-dominator argument is in the text.
    assert all(Q(n) * Q(1, n) == 1 for n in (1, 2, 10, 100))
    assert all(not (0 < Q(1, 2) < Q(1, n)) for n in (2, 10, 100))
