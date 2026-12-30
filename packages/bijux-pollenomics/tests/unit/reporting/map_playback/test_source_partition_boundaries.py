"""Source playback frames retain the reported chronological extent."""

from dataclasses import replace
from itertools import pairwise

import pytest
from bijux_pollenomics.reporting.map_playback import (
    PlaybackContractError,
    build_source_chronology_storyboards,
)
from bijux_pollenomics.reporting.map_playback.contracts import PlaybackFrame
from bijux_pollenomics.reporting.map_playback.source_chronology import (
    _partition_oldest_to_present,
)

from tests.unit.reporting.map_playback.support import NORDIC_COUNTRIES, source_layers


def test_fractional_source_extent_keeps_both_endpoints() -> None:
    frames = _partition_oldest_to_present(0.2, 100.2, width_bp=100)
    assert frames[0].older_bp == 100.2
    assert frames[-1].younger_bp == 0.2


def test_fractional_label_preserves_distinct_bounds_and_point() -> None:
    frames = _partition_oldest_to_present(1000.0001, 1000.0002, width_bp=100)
    assert frames[0].label == "1000.0001–1000.0002 BP"
    point = _partition_oldest_to_present(1000.0001, 1000.0001, width_bp=100)
    assert point[0].label == "1000.0001 BP"


@pytest.mark.parametrize("width", [0.5, True, 0, -1])
def test_source_width_requires_positive_integer(width: object) -> None:
    with pytest.raises(PlaybackContractError, match="positive integer"):
        _partition_oldest_to_present(0, 100, width_bp=width)  # type: ignore[arg-type]


def test_source_story_rejects_missing_middle_frames() -> None:
    stories, _ = build_source_chronology_storyboards(
        source_layers(), countries=NORDIC_COUNTRIES
    )
    story = stories[0]
    truncated = (story.frames[0], replace(story.frames[-1], ordinal=1))
    with pytest.raises(PlaybackContractError):
        replace(story, frames=truncated)


def test_source_story_rejects_overlapping_reversed_progression() -> None:
    stories, _ = build_source_chronology_storyboards(
        source_layers(), countries=NORDIC_COUNTRIES
    )
    frames = (
        PlaybackFrame(ordinal=0, younger_bp=0, older_bp=100, label="first"),
        PlaybackFrame(ordinal=1, younger_bp=80, older_bp=90, label="second"),
    )
    with pytest.raises(PlaybackContractError):
        replace(stories[0], frames=frames)


def test_modeled_context_retains_overlapping_windows() -> None:
    stories, _ = build_source_chronology_storyboards(
        source_layers(), countries=NORDIC_COUNTRIES
    )
    frames = (
        PlaybackFrame(ordinal=0, younger_bp=100, older_bp=200, label="first"),
        PlaybackFrame(ordinal=1, younger_bp=50, older_bp=150, label="second"),
    )
    modeled = replace(
        stories[0],
        evidence_role="modeled_context",
        selector_kind="modeled_metric",
        frames=frames,
        site_count=None,
    )
    assert modeled.frames == frames


@pytest.mark.parametrize("younger,older", [(0, 0), (0, 1), (0.2, 300.2)])
def test_source_partition_covers_exact_outer_bounds_and_joins(
    younger: float, older: float
) -> None:
    frames = _partition_oldest_to_present(younger, older, width_bp=100)
    assert frames[0].older_bp == older
    assert frames[-1].younger_bp == younger
    assert all(left.younger_bp == right.older_bp for left, right in pairwise(frames))


def test_unrepresentable_frame_width_is_refused() -> None:
    older = float(2**60)
    with pytest.raises(PlaybackContractError, match="represent"):
        _partition_oldest_to_present(older - 256, older, width_bp=100)
