"""Verify dependence and strict threshold in joint spatial laws."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.spatial_certificates.connectivity import (
    connection_probability,
)


def test_same_marginals_can_have_different_connection_probabilities() -> None:
    line = ((1,), (0, 2), (1,))
    positive, zero = (F(1),) * 3, (F(0),) * 3
    shared = ((F(1, 2), zero), (F(1, 2), positive))
    alternating = ((F(1, 2), (F(1), F(0), F(1))), (F(1, 2), (F(0), F(1), F(0))))
    for index in range(3):
        assert (
            sum(p * x[index] for p, x in shared)
            == sum(p * x[index] for p, x in alternating)
            == F(1, 2)
        )
    assert connection_probability(line, shared, frozenset({0}), frozenset({2})) == F(
        1, 2
    )
    assert (
        connection_probability(line, alternating, frozenset({0}), frozenset({2})) == 0
    )


def test_disconnected_path_strict_equality_and_invalid_graph() -> None:
    path = ((F(1), (F(1), F(1), F(1))),)
    assert (
        connection_probability(
            ((1,), (0, 2), (1,)), path, frozenset({0}), frozenset({2})
        )
        == 1
    )
    assert (
        connection_probability(((1,), (0,), ()), path, frozenset({0}), frozenset({2}))
        == 0
    )
    assert (
        connection_probability(
            ((1,), (0, 2), (1,)), path, frozenset({0}), frozenset({2}), F(1)
        )
        == 0
    )
    with pytest.raises(ValueError, match="symmetric"):
        connection_probability(
            ((1,), ()), ((F(1), (F(1), F(1))),), frozenset({0}), frozenset({1})
        )


def test_boolean_region_identity_is_not_a_cell_index() -> None:
    with pytest.raises(ValueError, match="regions"):
        connection_probability(
            ((1,), (0,)), ((F(1), (F(1), F(1))),), frozenset({True}), frozenset({0})
        )
