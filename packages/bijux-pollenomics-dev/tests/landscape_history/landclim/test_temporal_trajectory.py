"""Check ordered bins, group contraction and the maintained four-window source."""

from fractions import Fraction as F
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.inputs import WINDOWS
from bijux_pollenomics_dev.landscape_history.landclim.temporal_trajectory import (
    replay,
    trajectory,
)

ROOT = Path(__file__).resolve().parents[5]


def test_duration_weights_and_grouping_can_increase_reversal_excess() -> None:
    windows = ((0, 100), (100, 500), (500, 1000))
    profile = (
        (F(1, 2), F(0), F(1, 2)),
        (F(1, 5), F(1, 10), F(7, 10)),
        (F(0), F(1, 2), F(1, 2)),
    )
    result = trajectory(windows, profile)
    grouped = trajectory(windows, tuple((x + y, z) for x, y, z in profile))
    assert result.equal_window_mean != result.duration_weighted_index
    assert result.duration_weighted_index == (F(13, 100), F(29, 100), F(58, 100))
    assert result.reversal_excess == F(1, 5)
    assert grouped.endpoint_distance == 0
    assert grouped.total_path_variation < result.total_path_variation
    assert grouped.reversal_excess == F(2, 5)


def test_repeated_reordered_or_missing_windows_refuse() -> None:
    windows = ((0, 100), (100, 500), (500, 1000))
    shares = ((F(1),),) * 3
    for window_rows in (
        (windows[0], windows[0], windows[2]),
        windows[::-1],
        windows[::2],
    ):
        with pytest.raises(ValueError, match="windows"):
            trajectory(window_rows, shares)
    with pytest.raises(ValueError, match="composition"):
        trajectory(windows, shares[:-1])


def test_retained_four_window_source() -> None:
    result = replay(ROOT, WINDOWS[:4])
    south, _, _, empty, north = result["bands"]
    assert len(south.included) == 8
    assert north.included == ("1386", "1387", "1434", "1436")
    assert not empty.included and empty.taxa is None and empty.groups is None
    assert len(empty.excluded) == 3
    assert north.taxa is not None and north.groups is not None
    assert (
        sum(north.taxa.equal_window_mean)
        == sum(north.taxa.duration_weighted_index)
        == 1
    )
    assert float(north.taxa.total_path_variation) == pytest.approx(0.17242540450614788)
    assert float(north.taxa.endpoint_distance) == pytest.approx(0.12767022288601232)
    assert north.taxa.duration_weighted_index != north.taxa.equal_window_mean
    assert north.groups.total_path_variation < north.taxa.total_path_variation
