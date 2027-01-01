"""Check BP navigation and playback against their separate temporal contracts."""

import pytest

from bijux_pollenomics.core.temporal_semantics import resolve_temporal_window
from bijux_pollenomics.reporting.map_playback import PlaybackContractError
from bijux_pollenomics.reporting.map_playback.feature_reconciliation import (
    _closed_interval,
)


@pytest.mark.parametrize(
    ("bp", "expected"),
    [
        (-1, "unresolved"),
        (0, "recent_historical"),
        (1000, "recent_historical"),
        (1001, "late_holocene"),
        (3000, "late_holocene"),
        (3001, "mid_holocene"),
        (6000, "mid_holocene"),
        (6001, "early_holocene_and_older"),
    ],
)
def test_fieldwork_navigation_uses_declared_window_boundaries(
    bp: int, expected: str
) -> None:
    key, _ = resolve_temporal_window(time_start_bp=bp, time_end_bp=bp, time_mean_bp=bp)
    assert key == expected


@pytest.mark.parametrize(
    "row",
    [
        {"time_min_bp": -1, "time_max_bp": 10},
        {"time_min_bp": 10, "time_max_bp": 9},
        {"time_min_bp": None, "time_max_bp": 10},
        {"time_min_bp": True, "time_max_bp": 10},
        {"time_min_bp": 0, "time_max_bp": float("inf")},
    ],
)
def test_playback_refuses_invalid_closed_support(row: dict[str, object]) -> None:
    with pytest.raises(PlaybackContractError):
        _closed_interval(row)


def test_playback_accepts_zero_and_equal_explicit_bounds() -> None:
    assert _closed_interval({"time_min_bp": 0, "time_max_bp": 0}) == (0, 0)
    assert _closed_interval({"time_min_bp": 0, "time_max_bp": 10}) == (0, 10)
