"""Media playback uses source authority and the canonical frame partition."""

from copy import deepcopy

import pytest

from bijux_pollenomics.reporting.map_playback import PlaybackFrame, PlaybackStory
from bijux_pollenomics_dev.ci.atlas_media.contracts import AtlasMediaError
from bijux_pollenomics_dev.ci.atlas_media.source_authority import (
    SourceChronologyAuthority,
    SourceFacetAuthority,
)
from bijux_pollenomics_dev.ci.atlas_media.storyboards import (
    _exact_taxon_story,
    _selected_story,
)

COUNTRIES = ("Sweden",)


def _source_story_and_authority() -> tuple[
    dict[str, object], SourceChronologyAuthority
]:
    story = PlaybackStory(
        story_id="source-all",
        title="Source",
        dataset_id="neotoma",
        evidence_role="observation_chronology",
        selector_kind="source_sample_presence",
        selector_value="all",
        countries=COUNTRIES,
        site_count=1,
        node_count=1,
        observation_denominator=1,
        frames=(
            PlaybackFrame(0, 100, 200, "100–200 BP"),
            PlaybackFrame(1, 0, 100, "0–100 BP"),
        ),
    ).as_dict()
    facet = SourceFacetAuthority(
        selector_kind="source_sample_presence",
        selector_value="all",
        label=None,
        site_count=1,
        node_count=1,
        observation_denominator=1,
        time_min_bp=0,
        time_max_bp=200,
        intervals=((0, 200),),
        site_intervals=(("site", 0, 200),),
        observation_intervals=((1, 0, 200),),
    )
    return story, SourceChronologyAuthority(
        build_id="atlas-test",
        digest="1" * 64,
        asset_sha256=(),
        facets={("source_sample_presence", "all"): facet},
    )


@pytest.mark.parametrize("omitted", [0, -1])
def test_media_consumer_refuses_missing_outer_frame(omitted: int) -> None:
    story, authority = _source_story_and_authority()
    _selected_story(story, countries=COUNTRIES, source_authority=authority)
    altered = deepcopy(story)
    frames = altered["frames"]
    assert isinstance(frames, list)
    frames.pop(omitted)
    for ordinal, frame in enumerate(frames):
        frame["ordinal"] = ordinal
    altered["frame_count"] = len(frames)
    with pytest.raises(AtlasMediaError, match="temporal envelope differs"):
        _selected_story(altered, countries=COUNTRIES, source_authority=authority)


def test_media_exact_taxon_uses_fractional_source_bounds_and_labels() -> None:
    facet = {
        "feature_key": "source:neotoma:taxon:1",
        "source_taxon_id": "1",
        "label": "test taxon",
        "site_count": 1,
        "node_count": 1,
        "observation_denominator": 1,
        "time_start_bp": 0.2,
        "time_end_bp": 100.2,
    }
    story = _exact_taxon_story(facet, countries=COUNTRIES)
    frames = story["frames"]
    assert isinstance(frames, list)
    assert len(frames) == 1
    assert frames[0]["time_start_bp"] == 0.2
    facet["time_start_bp"] = 1000.0001
    facet["time_end_bp"] = 1000.0002
    story = _exact_taxon_story(facet, countries=COUNTRIES)
    frames = story["frames"]
    assert isinstance(frames, list)
    assert frames[0]["label"] == "1000.0001–1000.0002 BP"


def test_media_consumer_preserves_overlapping_modeled_windows() -> None:
    story = PlaybackStory(
        story_id="modeled-ol",
        title="Modeled",
        dataset_id="pangaea",
        evidence_role="modeled_context",
        selector_kind="modeled_metric",
        selector_value="OL",
        selector_family="vegetation",
        countries=COUNTRIES,
        frames=(
            PlaybackFrame(0, 100, 200, "first", "first", 1, 0, 0),
            PlaybackFrame(1, 50, 150, "second", "second", 1, 0, 0),
        ),
    ).as_dict()
    result = _selected_story(story, countries=COUNTRIES, source_authority=None)
    assert len(result.frames) == 2
