"""Exact controls for shared-age finite-state likelihoods."""

from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics.analysis.chronology.sedimentation_regimes import likelihood


def test_forward_recursion_agrees_with_independent_path_sum() -> None:
    rates = (F(1), F(2))
    initial = (F(1, 2), F(1, 2))
    matrix = ((F(3, 4), F(1, 4)), (F(1, 3), F(2, 3)))
    observations = (
        {F(1): F(1, 2), F(2): F(1, 3)},
        None,
        {F(i): F(1, i) for i in range(3, 7)},
    )
    expected = F(0)
    for a, b, c in product(range(2), repeat=3):
        expected += (
            initial[a]
            * observations[0][rates[a]]
            * matrix[a][b]
            * matrix[b][c]
            * observations[2][rates[a] + rates[b] + rates[c]]
        )
    assert (
        likelihood(rates, (F(1), F(2), F(3)), initial, matrix, observations) == expected
    )


def test_single_regime_and_boundary_transition() -> None:
    assert (
        likelihood(
            (F(2),), (F(1), F(3)), (F(1),), ((F(1),),), ({F(2): F(1)}, {F(6): F(1)})
        )
        == 1
    )
    assert (
        likelihood(
            (F(1), F(2)),
            (F(1), F(2)),
            (F(1), F(0)),
            ((F(0), F(1)), (F(1), F(0))),
            ({F(1): F(1)}, {F(3): F(1)}),
        )
        == 1
    )


def test_equal_rates_make_transitions_unidentifiable() -> None:
    args = ((F(1), F(1)), (F(1), F(2)), (F(1), F(0)))
    observations = ({F(1): F(1)}, {F(2): F(1)})
    assert (
        likelihood(*args, ((F(1), F(0)), (F(0), F(1))), observations)
        == likelihood(*args, ((F(0), F(1)), (F(1), F(0))), observations)
        == 1
    )


def test_missing_dates_and_invalid_support() -> None:
    assert likelihood((F(1),), (F(1),), (F(1),), ((F(1),),), (None,)) == 1
    with pytest.raises(ValueError, match="rates"):
        likelihood((F(0),), (F(1),), (F(1),), ((F(1),),), (None,))
    with pytest.raises(ValueError, match="depths"):
        likelihood((F(1),), (F(1), F(1)), (F(1),), ((F(1),),), (None, None))
