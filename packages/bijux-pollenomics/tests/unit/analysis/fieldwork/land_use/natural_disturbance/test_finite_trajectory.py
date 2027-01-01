"""Finite scenario controls do not establish an ecological cause."""

from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics.analysis.fieldwork.land_use.natural_disturbance.finite_trajectory import (
    minimum_additional_disturbance,
)


def test_joint_minimum_keeps_attaining_trajectory() -> None:
    states = ((F(1), F(4, 5)), (F(9, 10), F(2, 5)), (F(1, 2), F(1, 5)))
    cost, path = minimum_additional_disturbance(states, (F(1, 10), F(1, 10)))
    assert (cost, path) == (F(3, 10), (F(4, 5), F(2, 5), F(1, 2)))
    totals = [
        sum(
            (
                max(F(0), a - b - F(1, 10))
                for a, b in zip(candidate, candidate[1:], strict=False)
            ),
            F(0),
        )
        for candidate in product(*states)
    ]
    assert cost == min(totals)
    assert all(value in stage for value, stage in zip(path, states, strict=True))


def test_zero_disturbance_and_absent_or_invalid_support() -> None:
    assert minimum_additional_disturbance(((F(1, 2),), (F(2, 5),)), (F(1, 10),))[0] == 0
    for states, limits in (
        ((), ()),
        (((F(1),), ()), (F(0),)),
        (((F(2),),), ()),
        (((F(1),), (F(0),)), (F(-1),)),
    ):
        with pytest.raises(ValueError):
            minimum_additional_disturbance(states, limits)


def test_cartesian_relaxation_can_use_a_source_forbidden_joint_path() -> None:
    # Only these two complete paths are source-admissible.
    source_paths = ((F(1), F(1, 2)), (F(1, 2), F(0)))
    source_minimum = min(max(F(0), first - second) for first, second in source_paths)
    relaxed, witness = minimum_additional_disturbance(
        ((F(1), F(1, 2)), (F(1, 2), F(0))), (F(0),)
    )
    assert source_minimum == F(1, 2)
    assert relaxed == 0
    assert witness == (F(1, 2), F(1, 2))
    assert witness not in source_paths
