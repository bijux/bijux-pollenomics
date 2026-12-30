"""Verify attainable directions on both controlled and retained response boxes."""

from fractions import Fraction as F
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.abborrtjarnen_ppe_dependence.direction import (
    replay,
    shared_direction,
)

ROOT = Path(__file__).resolve().parents[6]
AXIS = ("Betula", "Cyperaceae", "Juniperus communis", "Pinus sylvestris", "Poaceae")


def test_constructed_shared_profiles_attain_both_directions() -> None:
    young = dict(zip(AXIS, (1, 1, 1, 4, 1), strict=True))
    old = dict(zip(AXIS, (4, 1, 1, 1, 1), strict=True))
    intervals = dict.fromkeys(AXIS, (F(1), F(2)))
    result = shared_direction(young, old, intervals)
    assert result.minimum < 0 < result.maximum
    assert not result.all_positive_profiles_increase
    for weights, target in (
        (result.minimizing_profile, result.minimum),
        (result.maximizing_profile, result.maximum),
    ):
        point = dict(zip(AXIS, ((v, v) for v in weights), strict=True))
        observed = shared_direction(young, old, point)
        assert (observed.minimum, observed.maximum) == (target, target)
    with pytest.raises(ValueError, match="ordered"):
        shared_direction(young, dict(reversed(tuple(old.items()))), intervals)


def test_retained_response_window_population() -> None:
    source = replay(ROOT)
    assert len(source["sample_ids"]) == 29
    assert len(source["pairs"]) == 6
    for boxes in source["pairs"].values():
        assert boxes[F(1, 2)].minimum < boxes[F(1, 10)].minimum
        assert boxes[F(1, 2)].minimum > 0
        assert boxes[F(1, 2)].all_positive_profiles_increase
    drift = source["minimum_independent_change"]
    assert all(row[F(1, 100)] > 0 for row in drift.values())
    assert any(row[F(1, 10)] < 0 for row in drift.values())
