"""Unrelated dates cannot narrow a factorized finite target support."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.conflicts.joint_projection import (
    constrain_unrelated_event,
)


def test_unrelated_filter_and_global_inconsistency() -> None:
    joint = tuple((F(target), F(other)) for target in (1, 2) for other in (10, 20))
    assert constrain_unrelated_event(joint, (F(10),)) == (
        (F(1), F(2)),
        (F(1), F(2)),
        True,
    )
    assert constrain_unrelated_event(joint, (F(30),)) == ((F(1), F(2)), (), True)
    assert constrain_unrelated_event(tuple(reversed(joint)), (F(20),))[1] == (
        F(1),
        F(2),
    )


def test_shared_support_can_narrow_and_missing_joint_is_refused() -> None:
    joint = ((F(1), F(10)), (F(2), F(20)))
    assert constrain_unrelated_event(joint, (F(10),)) == ((F(1), F(2)), (F(1),), False)
    with pytest.raises(ValueError):
        constrain_unrelated_event((), (F(10),))
    with pytest.raises(ValueError):
        constrain_unrelated_event(((F(1), 1.0),), (F(1),))  # type: ignore[arg-type]


def test_malformed_joint_states_refuse_before_hashing() -> None:
    with pytest.raises(ValueError):
        constrain_unrelated_event(([F(1), F(2)],), (F(2),))  # type: ignore[arg-type]
