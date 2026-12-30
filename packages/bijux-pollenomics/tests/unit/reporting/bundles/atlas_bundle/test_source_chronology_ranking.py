"""Candidate-only isolation for source chronology display facets."""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from bijux_pollenomics.analysis import (
    build_ranking_sensitivity_report,
    rank_localities,
)
from bijux_pollenomics.collection.contracts.models import ContextPointRecord
from bijux_pollenomics.collection.sources.sead.catalog.discovery import (
    DISCOVERY_LAYER_KEY,
)
from bijux_pollenomics.evidence import build_scientific_review_surface
from bijux_pollenomics.reporting.bundles import atlas_bundle
from bijux_pollenomics.reporting.bundles.atlas_bundle.evidence import (
    publish_evidence_and_rankings,
)
from bijux_pollenomics.reporting.bundles.atlas_bundle.ranking_context import (
    candidate_ranking_context_points,
)
from bijux_pollenomics.reporting.context.points import build_external_point_layer
from tests.unit.evidence.scientific_review.support import locality
from tests.unit.reporting.source_chronology.support import projection
from tests.unit.reporting.source_chronology.test_charcoal import (
    project as charcoal_projection,
)
from tests.unit.reporting.source_chronology.test_charcoal import (
    source as charcoal_source,
)


class _OutputPath:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.name = path.name

    def write_text(self, value: str, *, encoding: str) -> None:
        del value, encoding


def _bundle_paths(tmp_path: Path) -> SimpleNamespace:
    names = (
        "evidence_surface_json_path",
        "evidence_surface_markdown_path",
        "scientific_review_json_path",
        "scientific_review_markdown_path",
        "candidate_sites_csv_path",
        "candidate_sites_json_path",
        "candidate_sites_markdown_path",
        "candidate_site_sensitivity_json_path",
        "candidate_site_sensitivity_markdown_path",
        "candidate_ranking_engine_manifest_path",
    )
    return SimpleNamespace(
        **{name: _OutputPath(tmp_path / f"{name}.txt") for name in names}
    )


def _ordinary_layer() -> dict[str, object]:
    return {
        "key": "ordinary-context",
        "label": "Ordinary context",
        "source_name": "Context",
        "count": 1,
        "features": [
            {
                "record_id": "source-record:ordinary",
                "title": "ordinary",
                "latitude": 59.0,
                "longitude": 18.0,
                "record_count": 1,
            }
        ],
    }


def test_literal_charcoal_is_defensively_removed_from_candidate_context() -> None:
    charcoal = charcoal_projection(charcoal_source()).point_layers[0]
    ordinary = SimpleNamespace(layer_key="ordinary-context")
    charcoal_point = SimpleNamespace(layer_key=charcoal["key"])
    assert candidate_ranking_context_points([charcoal], (ordinary, charcoal_point)) == (
        ordinary,
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("candidate_ranking_eligible", True),
        ("scientific_selection_enabled", True),
        ("scientific_classification_eligible", True),
        ("propagation_status", "admitted"),
        ("semantic_role", "ordinary_context"),
        ("count", 2),
        ("edge_count", True),
    ],
)
def test_charcoal_cannot_change_posture_to_leak_into_candidate_context(
    field: str, value: object
) -> None:
    charcoal = charcoal_projection(charcoal_source()).point_layers[0]
    charcoal[field] = value
    with pytest.raises(ValueError, match="charcoal"):
        candidate_ranking_context_points([charcoal], ())


@pytest.mark.parametrize(
    "field,value",
    [
        ("propagation_eligible", True),
        ("candidate_generation_status", "admitted"),
        ("candidate_refusal_reason", None),
        ("record_count", 2),
        ("observation_denominator", True),
        ("edge_id", "edge"),
    ],
)
def test_charcoal_feature_cannot_claim_event_or_duplicate_observation_support(
    field: str, value: object
) -> None:
    charcoal = charcoal_projection(charcoal_source()).point_layers[0]
    charcoal["features"][0][field] = value
    with pytest.raises(ValueError, match="charcoal"):
        candidate_ranking_context_points([charcoal], ())


def test_canonical_source_projection_is_excluded_only_from_candidate_inputs() -> None:
    _, source_projection = projection()
    source_layers = [dict(layer) for layer in source_projection.point_layers]
    ordinary = _ordinary_layer()
    baseline = atlas_bundle._extract_context_points([ordinary])
    general = atlas_bundle._extract_context_points([ordinary, *source_layers])

    assert len(general) == len(baseline) + 3
    assert {
        point.layer_key
        for point in general
        if point.layer_key.startswith("neotoma-source-")
    } == {
        "neotoma-source-sample-pollen-context",
        "neotoma-source-ecological-code",
        "neotoma-source-exact-taxon",
    }
    assert (
        candidate_ranking_context_points([ordinary, *source_layers], general)
        == baseline
    )
    ranking_points = candidate_ranking_context_points(
        [ordinary, *source_layers], general
    )
    localities = (locality(),)
    assert rank_localities(localities, ranking_points) == rank_localities(
        localities, baseline
    )
    assert (
        build_ranking_sensitivity_report(localities, ranking_points).as_dict()
        == build_ranking_sensitivity_report(localities, baseline).as_dict()
    )

    scientific_review = build_scientific_review_surface(
        countries=("Sweden",),
        human_localities=localities,
        context_points=general,
        include_tracked_nonhuman_review=False,
    )
    chronology_layers = {
        row.context_layer_key
        for row in scientific_review.chronology_overlaps
        if row.context_layer_key.startswith("neotoma-source-")
    }
    assert chronology_layers == {
        "neotoma-source-sample-pollen-context",
        "neotoma-source-ecological-code",
        "neotoma-source-exact-taxon",
    }


def test_publication_retains_source_chronology_for_review_but_not_ranking(
    tmp_path: Path,
) -> None:
    _, source_projection = projection()
    source_layers = [dict(layer) for layer in source_projection.point_layers]
    captured: dict[str, tuple[ContextPointRecord, ...]] = {}

    def capture(name: str, context_points: tuple[ContextPointRecord, ...]) -> object:
        captured[name] = context_points
        return SimpleNamespace(as_dict=dict)

    surface = SimpleNamespace(
        ContextPointRecord=ContextPointRecord,
        json=SimpleNamespace(dumps=lambda value, indent: "{}"),
        summarize_localities=lambda samples: (),
        _extract_context_points=atlas_bundle._extract_context_points,
        build_atlas_evidence_surface=lambda **kwargs: capture(
            "evidence", kwargs["context_points"]
        ),
        build_scientific_review_surface=lambda **kwargs: capture(
            "scientific_review", kwargs["context_points"]
        ),
        rank_localities=lambda localities, context_points, **kwargs: (
            capture("ranking", context_points) and []
        ),
        build_ranking_sensitivity_report=lambda localities, context_points: capture(
            "sensitivity", context_points
        ),
        build_ranking_engine_manifest=lambda: SimpleNamespace(as_dict=dict),
        write_atlas_evidence_surface_json=lambda *args: None,
        render_atlas_evidence_surface_markdown=lambda value: "",
        write_scientific_review_surface_json=lambda *args: None,
        render_scientific_review_surface_markdown=lambda value: "",
        write_candidate_sites_csv=lambda *args: None,
        write_candidate_sites_json=lambda *args: None,
        render_candidate_site_markdown=lambda *args, **kwargs: "",
        write_candidate_site_sensitivity_json=lambda *args: None,
        render_candidate_site_sensitivity_markdown=lambda *args, **kwargs: "",
    )

    publish_evidence_and_rankings(
        title="Atlas",
        countries=("Sweden",),
        all_samples=(),
        context_root=Path("data"),
        bundle_paths=_bundle_paths(tmp_path),
        point_layers=source_layers,
        animal_localities=(),
        animal_coordinate_review=object(),
        extra_artifacts=[],
        surface=surface,
    )

    assert len(captured["evidence"]) == 3
    assert captured["scientific_review"] == captured["evidence"]
    assert captured["ranking"] == ()
    assert captured["sensitivity"] == ()


@pytest.mark.parametrize(
    "field,value",
    (
        ("propagation_status", "available"),
        ("edge_count", 1),
        ("edge_count", False),
        ("count", True),
        ("semantic_role", None),
    ),
)
def test_source_chronology_candidate_filter_fails_closed(
    field: str, value: object
) -> None:
    _, source_projection = projection()
    layers = [dict(layer) for layer in source_projection.point_layers]
    if value is None:
        layers[0].pop(field)
    else:
        layers[0][field] = value
    general = atlas_bundle._extract_context_points(
        [dict(layer) for layer in source_projection.point_layers]
    )

    with pytest.raises(ValueError, match="source chronology candidate-ranking"):
        candidate_ranking_context_points(layers, general)


@pytest.mark.parametrize(
    "reason",
    (
        "unknown_refusal",
        "source_taxon_equivalence_not_reviewed",
    ),
)
def test_source_chronology_candidate_filter_requires_exact_refusal_reason(
    reason: str,
) -> None:
    _, source_projection = projection()
    layers = [dict(layer) for layer in source_projection.point_layers]
    raw_features = layers[0]["features"]
    assert isinstance(raw_features, list)
    features = [dict(feature) for feature in raw_features if isinstance(feature, dict)]
    features[0]["candidate_refusal_reason"] = reason
    layers[0]["features"] = features
    general = atlas_bundle._extract_context_points(
        [dict(layer) for layer in source_projection.point_layers]
    )

    with pytest.raises(ValueError, match="feature posture differs"):
        candidate_ranking_context_points(layers, general)


def test_source_chronology_feature_marker_prevents_coordinated_layer_disguise() -> None:
    _, source_projection = projection()
    layers = [dict(layer) for layer in source_projection.point_layers]
    layers[0]["semantic_role"] = "ordinary_context"
    layers[0]["key"] = "ordinary-context"
    layers[0]["node_level"] = "ordinary"
    general = atlas_bundle._extract_context_points(
        [dict(layer) for layer in source_projection.point_layers]
    )

    with pytest.raises(ValueError, match="candidate-ranking posture differs"):
        candidate_ranking_context_points(layers, general)


def test_ranked_sead_rows_keep_native_ownership_when_the_drawer_is_shared() -> None:
    root = Path(__file__).resolve().parents[7]
    source = root / "data/sead/derived/sweden_archaeology_site_discovery.geojson"
    document = json.loads(source.read_bytes())
    selected = [
        feature
        for feature in document["features"]
        if feature["properties"]["record_id"].startswith("4149:")
    ]
    layer = build_external_point_layer(
        {"type": "FeatureCollection", "features": selected}
    )
    assert layer["key"] == DISCOVERY_LAYER_KEY
    features = cast(list[dict[str, Any]], layer["features"])
    for feature in features:
        feature["record_id"] = "sead:site:4149"
    projected = atlas_bundle._extract_context_points([layer])
    assert len(projected) == 73
    assert {row.record_id for row in projected} == {
        feature["properties"]["record_id"] for feature in selected
    }
    assert all(feature["record_id"] == "sead:site:4149" for feature in features)
    anchor = locality()
    coordinate = replace(
        anchor.coordinates,
        latitude=projected[0].latitude,
        longitude=projected[0].longitude,
    )
    localities = (replace(anchor, coordinates=coordinate),)
    points = candidate_ranking_context_points([layer], projected)
    baseline = rank_localities(localities, points)
    assert baseline[0].nearby_context_points == len(selected)
    assert rank_localities(localities, (*points, points[0])) == baseline
    assert rank_localities(localities, reversed(points)) == baseline
    features[0]["record_id"] = "sead:site:4150"
    with pytest.raises(ValueError, match="differs from its mapped site"):
        atlas_bundle._extract_context_points([layer])
