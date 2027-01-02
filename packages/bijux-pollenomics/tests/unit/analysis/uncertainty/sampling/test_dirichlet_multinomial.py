"""Exact distribution and covariance controls for conditional count variation."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.sampling.dirichlet_multinomial import (
    covariance,
    probability,
)


def test_exact_law_and_covariance() -> None:
    alpha = (Q(1), Q(1))
    outcomes = ((0, 2), (1, 1), (2, 0))
    weights = [probability(alpha, x) for x in outcomes]
    assert weights == [Q(1, 3)] * 3
    mean = sum((x[0] * w for x, w in zip(outcomes, weights, strict=True)), Q())
    variance = sum(
        ((x[0] - mean) ** 2 * w for x, w in zip(outcomes, weights, strict=True)), Q()
    )
    cross = sum(
        (
            (x[0] - mean) * (x[1] - mean) * w
            for x, w in zip(outcomes, weights, strict=True)
        ),
        Q(),
    )
    assert mean == 1
    assert (
        covariance(alpha, 2)
        == ((variance, cross), (cross, variance))
        == ((Q(2, 3), -Q(2, 3)), (-Q(2, 3), Q(2, 3)))
    )
    assert all(sum(row, Q()) == 0 for row in covariance((Q(1), Q(2), Q(3)), 7))


def test_identifiability_and_concentration_limit() -> None:
    for alpha in ((Q(1), Q(1)), (Q(10), Q(10))):
        assert probability(alpha, (1, 0)) == probability(alpha, (0, 1)) == Q(1, 2)
        assert covariance(alpha, 1)[0][0] == Q(1, 4)
    assert probability((Q(1), Q(1)), (2, 0)) == Q(1, 3)
    assert probability((Q(10), Q(10)), (2, 0)) == Q(11, 42)
    error = covariance((Q(1000), Q(1000)), 4)[0][0] - Q(1)
    assert error == Q(3, 2001)


def test_invalid_shapes_totals_and_axes() -> None:
    for alpha, n in (
        ((Q(0), Q(1)), 2),
        ((Q(1),), 2),
        ((Q(1), Q(1)), -1),
        ((Q(1), Q(1)), True),
    ):
        with pytest.raises(ValueError):
            covariance(alpha, n)
    with pytest.raises(ValueError, match="axes"):
        probability((Q(1), Q(1)), (1, 0, 0))
    with pytest.raises(ValueError, match="counts"):
        probability((Q(1), Q(1)), (-1, 2))
