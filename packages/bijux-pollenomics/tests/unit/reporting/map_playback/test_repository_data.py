"""Committed-data proof for playback discovery and frame accounting."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from bijux_pollenomics.reporting.context.points import build_external_point_layer
from bijux_pollenomics.reporting.context.polygons import build_external_polygon_layer
from bijux_pollenomics.reporting.map_document.evidence_projection.neotoma import (
    _project_neotoma,
)
from bijux_pollenomics.reporting.map_playback import (
    build_exact_taxon_storyboard,
    build_modeled_context_storyboards,
    build_source_chronology_storyboards,
)
from bijux_pollenomics.reporting.modeled_context.manifest import (
    build_modeled_context_manifest,
)
from tests.unit.reporting.map_playback.support import NORDIC_COUNTRIES

REPOSITORY_ROOT = Path(__file__).resolve().parents[6]
pytestmark = pytest.mark.generated_artifacts


def test_committed_modeled_source_reconciles_selected_playback_counts() -> None:
    path = (
        REPOSITORY_ROOT
        / "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
    )
    layer = build_external_polygon_layer(
        json.loads(path.read_text(encoding="utf-8")), source_path=path
    )
    manifest = build_modeled_context_manifest([layer])
    sweden = build_modeled_context_storyboards(manifest, countries=("Sweden",))[0]
    nordic = build_modeled_context_storyboards(manifest, countries=NORDIC_COUNTRIES)[0]
    assert sweden.frames[0].source_window_label == "11200-11700 BP"
    assert (
        sweden.frames[0].feature_count,
        sweden.frames[0].no_pollen_data_count,
    ) == (26, 15)
    assert (
        nordic.frames[0].feature_count,
        nordic.frames[0].no_pollen_data_count,
    ) == (75, 48)


def test_committed_neotoma_projection_builds_complete_real_story_inventory() -> None:
    source_path = (
        REPOSITORY_ROOT / "data/neotoma/normalized/nordic_pollen_sites.geojson"
    )
    base_layer = build_external_point_layer(
        json.loads(source_path.read_text(encoding="utf-8")),
        source_path=source_path,
    )
    _details, _accounting, layers = _project_neotoma(
        REPOSITORY_ROOT / "data", base_layer
    )

    result = build_source_chronology_storyboards(
        layers,
        countries=NORDIC_COUNTRIES,
    )
    stories, exact_taxa = result
    frame_counts = {story.selector_value: len(story.frames) for story in stories}
    assert frame_counts == {
        "all": 230,
        "TRSH": 230,
        "UPHE": 230,
        "AQVP": 192,
        "avena": 140,
        "hordeum": 124,
        "triticum": 107,
        "secale": 45,
        "cerealia": 119,
    }
    preset_denominators = {
        story.selector_value: (
            story.site_count,
            story.node_count,
            story.observation_denominator,
        )
        for story in stories
        if story.selector_kind == "source_label_preset"
    }
    assert preset_denominators == {
        "avena": (36, 110, 110),
        "hordeum": (57, 572, 572),
        "triticum": (49, 375, 375),
        "secale": (66, 707, 707),
        "cerealia": (56, 676, 676),
    }
    assert len(exact_taxa) == 972
    assert len({taxon.feature_key for taxon in exact_taxa}) == 972
    for taxon in exact_taxa:
        story = build_exact_taxon_storyboard(taxon, countries=NORDIC_COUNTRIES)
        assert story.frames[0].older_bp == taxon.older_bp
        assert story.frames[-1].younger_bp == taxon.younger_bp

    fractional = next(
        taxon
        for taxon in exact_taxa
        if taxon.younger_bp != taxon.older_bp
        and (
            not float(taxon.younger_bp).is_integer()
            or not float(taxon.older_bp).is_integer()
        )
    )
    selected = build_exact_taxon_storyboard(
        fractional,
        countries=NORDIC_COUNTRIES,
    )
    assert len(selected.frames) == math.ceil(
        (fractional.older_bp - fractional.younger_bp) / 100
    )
    assert selected.frames[0].older_bp == fractional.older_bp
    assert selected.frames[-1].younger_bp == fractional.younger_bp
    serialized = selected.as_dict()["frames"]
    assert isinstance(serialized, list)
    assert serialized[0]["source_taxon"] == fractional.feature_key
    assert serialized[0]["countries"] == list(NORDIC_COUNTRIES)
    assert serialized[0]["time_end_bp"] == fractional.older_bp
    assert serialized[-1]["time_start_bp"] == fractional.younger_bp

    exact_instants = [
        taxon for taxon in exact_taxa if taxon.younger_bp == taxon.older_bp
    ]
    assert len(exact_instants) == 100
    instant_story = build_exact_taxon_storyboard(
        exact_instants[0],
        countries=NORDIC_COUNTRIES,
    )
    instant_frames = instant_story.as_dict()["frames"]
    assert isinstance(instant_frames, list)
    assert len(instant_frames) == 1
    assert instant_frames[0]["time_start_bp"] == instant_frames[0]["time_end_bp"]
