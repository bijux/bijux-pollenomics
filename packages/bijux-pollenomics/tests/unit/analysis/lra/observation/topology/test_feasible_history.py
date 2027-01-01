from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.topology.feasible_history import (
    History,
    feasible,
)


def test_joint_topology_bounds_and_independent_restriction() -> None:
    merged = History("merged", "M", Q(1), Q(0), Q(1, 2))
    split = History("split", "M", Q(1, 2), Q(0), Q(1, 2))
    witnesses = feasible((merged, split), "M", Q(1, 4))
    assert witnesses == (
        ("merged", Q(1, 4)),
        ("split", Q(1, 2)),
    )
    assert (
        min(value for _, value in witnesses),
        max(value for _, value in witnesses),
    ) == (Q(1, 4), Q(1, 2))
    assert feasible((merged,), "M", Q(1, 4)) == (("merged", Q(1, 4)),)
    assert feasible((merged, split), "M", Q(3, 4)) == ()
    with pytest.raises(ValueError, match="no topology support"):
        feasible((merged, split), "other", Q(1, 4))


def test_invalid_and_duplicate_histories_are_refused() -> None:
    valid = History("a", "M", Q(1), Q(0), Q(1, 2))
    with pytest.raises(ValueError):
        feasible((valid, valid), "M", Q(1, 4))
    with pytest.raises(ValueError):
        feasible((History("a", "M", Q(0), Q(0), Q(1)),), "M", Q(0))
