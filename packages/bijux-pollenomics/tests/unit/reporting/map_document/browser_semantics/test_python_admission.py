from __future__ import annotations

import json
import subprocess

from bijux_pollenomics.reporting.map_document.browser_coordinates import (
    browser_coordinate_pair,
)
from bijux_pollenomics.reporting.map_document.coordinates import point_coordinate_pair
from bijux_pollenomics.reporting.map_document.evidence import normalize_atlas_evidence
from bijux_pollenomics.reporting.map_document.state import build_map_document_state
from bijux_pollenomics.reporting.map_document.static_assets.indexes import build_indexes
from bijux_pollenomics.reporting.map_document.static_assets.nodes import (
    node_asset_selection,
)
from bijux_pollenomics.reporting.map_document.template import MAP_DOCUMENT_TEMPLATE
from bijux_pollenomics.reporting.map_document.temporal_admission import (
    feature_interval,
    feature_temporal_admission,
)
from bijux_pollenomics.reporting.map_publication import MapScopePolicy


def _policy() -> MapScopePolicy:
    return MapScopePolicy(
        key="test",
        label="Test",
        eyebrow_label="Test",
        summary="Test",
        bounds_summary="Test",
        default_basemap="none",
        initial_diameter_km=0,
        minimum_bounds=((10.0, 10.0), (20.0, 20.0)),
        filter_surfaces=(),
        legend_sections=(),
        visible_caveats=(),
        engine_summary="Test",
    )


def test_coordinate_admission_preserves_zero_and_rejects_missing_or_impossible() -> (
    None
):
    assert point_coordinate_pair({"latitude": 0, "longitude": "0"}) == (0, 0)
    assert point_coordinate_pair({"latitude": -33.9, "longitude": -70.7}) == (
        -33.9,
        -70.7,
    )
    assert point_coordinate_pair({"latitude": None, "longitude": 0}) is None
    assert point_coordinate_pair({"latitude": False, "longitude": 0}) is None
    assert point_coordinate_pair({"latitude": 91, "longitude": 0}) is None
    assert point_coordinate_pair({"latitude": 0, "longitude": -181}) is None


def test_golden_zero_bp_and_missing_age_remain_distinct_in_map_data() -> None:
    dated = {
        "time_start_bp": 0,
        "time_end_bp": 0,
        "temporal_semantics": {
            "comparability_posture": "numeric_interval",
            "evidence_class": "controlled_numeric_fixture",
            "precision_posture": "controlled_point",
        },
    }
    missing = {"time_start_bp": None, "time_end_bp": None}

    assert feature_temporal_admission(dated) == ("admitted", (0.0, 0.0))
    assert feature_temporal_admission(missing) == ("absent", None)
    assert feature_interval(dated) == (0.0, 0.0)
    assert feature_interval(missing) is None


def test_bounds_use_only_complete_admitted_coordinate_pairs() -> None:
    invalid_state = build_map_document_state(
        policy=_policy(),
        point_layers=[
            {
                "features": [
                    {"latitude": -50, "longitude": None},
                    {"latitude": None, "longitude": -50},
                    {"latitude": "nan", "longitude": ""},
                ]
            }
        ],
        polygon_layers=[],
    )
    zero_state = build_map_document_state(
        policy=_policy(),
        point_layers=[{"features": [{"latitude": 0, "longitude": 0}]}],
        polygon_layers=[],
    )

    assert invalid_state.bounds == [[10.0, 10.0], [20.0, 20.0]]
    assert zero_state.bounds == [[0.0, 0.0], [20.0, 20.0]]


def test_initial_fit_uses_browser_coordinate_grammar_without_changing_native_admission() -> (
    None
):
    visible = {"latitude": "0x28", "longitude": "0x32"}
    malformed = {"latitude": "8_0", "longitude": "1_5_0"}
    state = build_map_document_state(
        policy=_policy(),
        point_layers=[{"features": [visible, malformed]}],
        polygon_layers=[],
    )
    assert state.bounds == [[10.0, 10.0], [40.0, 50.0]]
    assert visible == {"latitude": "0x28", "longitude": "0x32"}
    assert malformed == {"latitude": "8_0", "longitude": "1_5_0"}
    assert point_coordinate_pair(visible) is None
    assert point_coordinate_pair(malformed) == (80.0, 150.0)


def test_spatial_indexes_and_chunk_bounds_exclude_impossible_coordinates() -> None:
    features = [
        {"latitude": 0, "longitude": 0, "country": "Sweden"},
        {"latitude": 91, "longitude": 18, "country": "Sweden"},
        {"latitude": None, "longitude": 18, "country": "Sweden"},
    ]
    indexes = build_indexes([{"key": "sites", "features": features}])
    selection = node_asset_selection(
        {
            "layer_kind": "point",
            "layer_index": 0,
            "layer_key": "sites",
            "country_keys": ["Sweden"],
            "features": features,
        }
    )

    assert indexes["spatial_degree_feature_indexes"] == {"0:0": {"sites": [0]}}
    assert selection["bounds"] == [0.0, 0.0, 0.0, 0.0]


def test_spatial_metadata_covers_browser_numeric_string_coordinates() -> None:
    features = [
        {"latitude": 1, "longitude": 1, "country": "Sweden"},
        {"latitude": "0x2", "longitude": "0b10", "country": "Sweden"},
    ]
    indexes = build_indexes([{"key": "sites", "features": features}])
    selection = node_asset_selection(
        {
            "layer_kind": "point",
            "layer_index": 0,
            "layer_key": "sites",
            "country_keys": ["Sweden"],
            "features": features,
        }
    )
    assert indexes["spatial_degree_feature_indexes"]["2:2"] == {"sites": [1]}
    assert selection["bounds"] == [1.0, 1.0, 2.0, 2.0]
    start = MAP_DOCUMENT_TEMPLATE.index("function staticAtlasViewportNeeded")
    end = MAP_DOCUMENT_TEMPLATE.index("function staticAtlasNodeSelectionNeeded", start)
    script = (
        "const map={_loaded:true,getBounds:()=>({getSouth:()=>1.9,"
        "getWest:()=>1.9,getNorth:()=>2.1,getEast:()=>2.1})};"
        + MAP_DOCUMENT_TEMPLATE[start:end]
        + "console.log(JSON.stringify(staticAtlasViewportNeeded("
        + json.dumps(selection)
        + ")));"
    )
    browser = subprocess.run(
        ["node", "-e", script], capture_output=True, text=True, check=True
    )
    assert json.loads(browser.stdout) is True


def test_python_coordinate_admission_matches_browser_string_grammar() -> None:
    values = ["0x2", "0b10", "0o2", "\ufeff 2.0 ", "1_0", "٢", "+0x2", "\u00852", " "]
    start = MAP_DOCUMENT_TEMPLATE.index("function finiteCoordinateValue")
    end = MAP_DOCUMENT_TEMPLATE.index("function featureCoordinatePair", start)
    script = MAP_DOCUMENT_TEMPLATE[start:end] + (
        "console.log(JSON.stringify("
        + json.dumps(values)
        + ".map(value => finiteCoordinateValue(value, -90, 90))));"
    )
    browser = json.loads(
        subprocess.run(
            ["node", "-e", script], capture_output=True, text=True, check=True
        ).stdout
    )
    admitted = [
        browser_coordinate_pair({"latitude": value, "longitude": 1}) for value in values
    ]
    assert [pair[0] if pair is not None else None for pair in admitted] == browser
    assert browser == [2, 2, 2, 2, None, None, None, None, None]


def test_null_interval_uses_valid_mean_age_across_state_and_static_metadata() -> None:
    feature = {
        "latitude": 59,
        "longitude": 18,
        "country": "Sweden",
        "time_start_bp": None,
        "time_end_bp": None,
        "time_mean_bp": 123.25,
        "temporal_semantics": {
            "comparability_posture": "numeric_interval_with_caveat",
            "evidence_class": "controlled_numeric_fixture",
            "precision_posture": "controlled_fractional_point",
        },
    }
    state = build_map_document_state(
        policy=_policy(),
        point_layers=[{"key": "sites", "features": [feature]}],
        polygon_layers=[],
    )
    indexes = build_indexes([{"key": "sites", "features": [feature]}])
    selection = node_asset_selection(
        {
            "layer_kind": "point",
            "layer_index": 0,
            "layer_key": "sites",
            "country_keys": ["Sweden"],
            "features": [feature],
        }
    )

    assert (state.time_min_bp, state.time_max_bp) == (123, 124)
    assert indexes["time_interval_feature_indexes"] == [[123.25, 123.25, "sites", 0]]
    assert selection["time_min_bp"] == 123.25
    assert selection["time_max_bp"] == 123.25
    assert selection["untimed_record_count"] == 0
    assert selection["chronology_absent_record_count"] == 0
    assert selection["refused_chronology_record_count"] == 0
    assert selection["contextual_chronology_record_count"] == 0


def test_post_1950_bp_interval_is_refused_from_static_time_metadata() -> None:
    feature = {
        "latitude": 68,
        "longitude": 19,
        "country": "Sweden",
        "time_start_bp": -54,
        "time_end_bp": -51,
    }
    state = build_map_document_state(
        policy=_policy(),
        point_layers=[{"key": "sites", "features": [feature]}],
        polygon_layers=[],
    )
    indexes = build_indexes([{"key": "sites", "features": [feature]}])
    selection = node_asset_selection(
        {
            "layer_kind": "point",
            "layer_index": 0,
            "layer_key": "sites",
            "country_keys": ["Sweden"],
            "features": [feature],
        }
    )

    assert not state.has_time_data
    assert (state.time_min_bp, state.time_max_bp) == (0, 0)
    assert indexes["time_interval_feature_indexes"] == []
    assert selection["time_min_bp"] is None
    assert selection["time_max_bp"] is None
    assert selection["untimed_record_count"] == 1
    assert selection["chronology_absent_record_count"] == 0
    assert selection["refused_chronology_record_count"] == 1
    assert selection["contextual_chronology_record_count"] == 0


def test_explicit_temporal_refusal_overrides_numeric_fields_in_static_indexes() -> None:
    feature = {
        "latitude": 59,
        "longitude": 18,
        "country": "Sweden",
        "time_start_bp": 100,
        "time_end_bp": 200,
        "temporal_semantics": {
            "comparability_posture": "refused",
            "refusal_reason_code": "source_age_system_not_comparable",
        },
    }
    indexes = build_indexes([{"key": "sites", "features": [feature]}])
    selection = node_asset_selection(
        {
            "layer_kind": "point",
            "layer_index": 0,
            "layer_key": "sites",
            "country_keys": ["Sweden"],
            "features": [feature],
        }
    )

    assert indexes["time_interval_feature_indexes"] == []
    assert selection["time_min_bp"] is None
    assert selection["time_max_bp"] is None
    assert selection["untimed_record_count"] == 1
    assert selection["chronology_absent_record_count"] == 0
    assert selection["refused_chronology_record_count"] == 1
    assert selection["contextual_chronology_record_count"] == 0


def test_invalid_declared_mean_does_not_fall_through_to_year_age() -> None:
    feature = {
        "latitude": 59,
        "longitude": 18,
        "country": "Sweden",
        "time_start_bp": None,
        "time_end_bp": None,
        "time_mean_bp": "bad",
        "time_year_bp": 123,
    }
    state = build_map_document_state(
        policy=_policy(),
        point_layers=[{"key": "sites", "features": [feature]}],
        polygon_layers=[],
    )
    indexes = build_indexes([{"key": "sites", "features": [feature]}])

    assert not state.has_time_data
    assert indexes["time_interval_feature_indexes"] == []


def test_node_selection_separates_absent_refused_and_contextual_chronology() -> None:
    selection = node_asset_selection(
        {
            "layer_kind": "point",
            "layer_index": 0,
            "layer_key": "sites",
            "country_keys": ["Sweden"],
            "features": [
                {"latitude": 59, "longitude": 18},
                {"latitude": 59, "longitude": 18, "time_mean_bp": "bad"},
                {
                    "latitude": 59,
                    "longitude": 18,
                    "temporal_semantics": {"comparability_posture": "context_only"},
                },
            ],
        }
    )

    assert selection["untimed_record_count"] == 3
    assert selection["chronology_absent_record_count"] == 1
    assert selection["refused_chronology_record_count"] == 1
    assert selection["contextual_chronology_record_count"] == 1


def test_subgroup_is_a_first_class_scientific_resolution() -> None:
    evidence = normalize_atlas_evidence(
        detail_records=[],
        edge_records=[],
        sequence_records=[],
        scientific_signals=[
            {
                "signal_id": "subgroup:cereals",
                "feature_key": "cereals",
                "label": "Cereals",
                "resolution": "subgroup",
                "status": "accepted",
            }
        ],
    )

    assert evidence.scientific_signals[0]["resolution"] == "subgroup"
