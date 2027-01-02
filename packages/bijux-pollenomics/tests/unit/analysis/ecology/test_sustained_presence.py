"""Exact synthetic controls; these do not qualify a Swedish source."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.ecology.sustained_presence import sustained_presence


def test_sparse_positive_observation_does_not_force_duration() -> None:
    sustained = ((F(0), F(1)), (F(2), F(1)))
    brief = ((F(0), F(0)), (F(1), F(1)), (F(2), F(0)))
    result = sustained_presence(
        (sustained, brief),
        (),
        threshold=F(3, 4),
        duration=F(1),
        detections=((F(1), True),),
        detection_threshold=F(3, 4),
    )
    assert result.feasible == (0, 1)
    assert result.starts == ((0, ((F(0), F(1)),)), (1, ()))
    assert result.forced is False
    assert sustained_presence(
        (sustained, brief),
        (),
        threshold=F(3, 4),
        duration=F(1),
        detections=((F(0), False),),
        detection_threshold=F(3, 4),
    ).feasible == (1,)
    constrained = sustained_presence(
        (sustained, brief),
        ((F(0), F(1)), (F(1), F(1))),
        threshold=F(3, 4),
        duration=F(1),
    )
    assert constrained.feasible == (0,)
    assert constrained.forced is True


def test_threshold_crossings_and_no_feasible_history_are_distinct() -> None:
    ramp = ((F(0), F(0)), (F(2), F(1)), (F(4), F(1)), (F(6), F(0)))
    result = sustained_presence((ramp,), (), threshold=F(1, 2), duration=F(2))
    assert result.starts == ((0, ((F(1), F(3)),)),)
    assert result.forced is True
    conflict = sustained_presence(
        (ramp,), ((F(2), F(0)),), threshold=F(1, 2), duration=F(2)
    )
    assert conflict.feasible == ()
    assert conflict.forced is None
    without = sustained_presence((ramp,), (), threshold=F(1), duration=F(3))
    assert without.starts == ((0, ()),)
    assert without.forced is False


def test_refuses_discontinuous_or_invalid_support() -> None:
    jump = ((F(0), F(0)), (F(1), F(0)), (F(1), F(1)), (F(2), F(1)))
    with pytest.raises(ValueError, match="continuous"):
        sustained_presence((jump,), (), threshold=F(1, 2), duration=F(1))
    with pytest.raises(ValueError):
        sustained_presence((jump,), (), threshold=F(1, 2), duration=F(0))
    with pytest.raises(ValueError, match="outside"):
        sustained_presence(
            (((F(0), F(0)), (F(1), F(1))),),
            ((F(2), F(1)),),
            threshold=F(1, 2),
            duration=F(1),
        )
