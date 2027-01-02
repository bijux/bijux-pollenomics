"""Map filters and indexes preserve dated sample gaps in locality coverage."""

from __future__ import annotations

import json

import pytest

from bijux_pollenomics.adna.domain.models import AdnaChronology
from bijux_pollenomics.reporting.map_document.static_assets.indexes import build_indexes
from bijux_pollenomics.reporting.map_document.temporal_admission import (
    feature_occurrence_intervals,
    feature_temporal_admission,
)

from ..support import run_node_json, template_block
from .support import _feature


def test_browser_filter_preserves_gap_but_keeps_display_extent() -> None:
    feature = _feature()
    # Published locality coverage is text context; samples own numeric intervals.
    feature["time_start_bp"] = None
    feature["time_end_bp"] = None
    feature["temporal_semantics"] = AdnaChronology(
        original_text="Sample coverage hull (display only)",
        time_start_bp=100,
        time_end_bp=310,
        time_mean_bp=205,
        dating_basis="locality_sample_coverage",
        evidence_class="locality_sample_coverage_hull",
        precision_posture="display_coverage_only",
    ).as_temporal_semantics(source_family="controlled")
    source = template_block(
        "function finiteTimeValue", "function pointFeatureInTimeWindow"
    )
    observed = run_node_json(
        "const TIME_HAS_DATA=true;let timeStartBp=200;function timeWindowEndBp(){return timeStartBp;}function timeFilterUsesFullExtent(){return false;}"
        + source
        + "\nconst feature="
        + json.dumps(feature)
        + ";const layer={applies_time_filter:true};"
        + "const gap=featureInTimeWindow(layer,feature);timeStartBp=105;const young=featureInTimeWindow(layer,feature);timeStartBp=305;const old=featureInTimeWindow(layer,feature);console.log(JSON.stringify({gap,young,old,admission:featureTimeAdmission(feature)}));"
    )
    assert observed["gap"] is False
    assert observed["young"] is True
    assert observed["old"] is True
    assert observed["admission"]["window"] == {"start": 100, "end": 310}
    assert len(observed["admission"]["windows"]) == 2
    assert feature_temporal_admission(feature) == ("admitted", (100, 310))
    assert feature_occurrence_intervals(feature) == ((100, 110), (300, 310))


def test_static_selection_index_keeps_actual_sample_components() -> None:
    feature = _feature()
    feature["temporal_semantics"] = {
        "schema_version": "temporal-semantics.v1",
        "comparability_posture": "contextual_label_only",
    }
    feature["time_start_bp"], feature["time_end_bp"] = 0, 999999
    index = build_indexes([{"key": "animal", "features": [feature]}])
    assert index["time_interval_feature_indexes"] == [
        [100, 110, "animal", 0],
        [300, 310, "animal", 0],
    ]


@pytest.mark.parametrize(
    "kind", ["unknown", "duplicate", "partial", "negative", "wrong_schema"]
)
def test_malformed_sample_support_is_refused_consistently(kind: str) -> None:
    feature = _feature()
    supports = feature["sample_chronologies"]
    assert isinstance(supports, list)
    first = supports[0]
    assert isinstance(first, dict)
    if kind == "unknown":
        first["sample_id"] = "unowned"
    elif kind == "duplicate":
        supports.append(first)
    elif kind == "wrong_schema":
        first["schema_version"] = "unqualified"
    else:
        first["chronology"] = {
            "time_start_bp": -1 if kind == "negative" else 100,
            "time_end_bp": 110 if kind == "negative" else None,
        }
    observed = run_node_json(
        template_block("function finiteTimeValue", "function pointFeatureInTimeWindow")
        + "\nconsole.log(JSON.stringify(featureTimeAdmission("
        + json.dumps(feature)
        + ")));"
    )
    assert observed == {"status": "refused", "window": None}
    assert feature_temporal_admission(feature) == ("refused", None)


def test_owned_support_does_not_bypass_existing_feature_refusal() -> None:
    feature = _feature() | {
        "temporal_semantics": {
            "comparability_posture": "refused",
            "refusal_reason_code": "source_age_system_not_comparable",
        }
    }
    observed = run_node_json(
        template_block("function finiteTimeValue", "function pointFeatureInTimeWindow")
        + "\nconsole.log(JSON.stringify(featureTimeAdmission("
        + json.dumps(feature)
        + ")));"
    )
    assert observed == {"status": "refused", "window": None}
    assert feature_temporal_admission(feature) == ("refused", None)
    assert feature_occurrence_intervals(feature) == ()


def test_aadr_browser_and_index_keep_claim_gaps_and_dataset_ownership() -> None:
    feature = {
        "record_id": "aadr:held-sample",
        "time_start_bp": 1000,
        "time_end_bp": 3000,
        "time_mean_bp": None,
        "time_year_bp": None,
        "temporal_semantics": {
            "source_family": "aadr",
            "precision_posture": "sample_coverage_envelope",
            "comparability_posture": "contextual_label_only",
        },
        "aadr_date_claim_components": [
            {"younger_bp": 1000, "older_bp": 1000, "datasets": ["1240k"]},
            {"younger_bp": 3000, "older_bp": 3000, "datasets": ["ho"]},
        ],
    }
    claimed = feature_occurrence_intervals(feature)
    assert claimed == ((1000, 1000), (3000, 3000))
    assert feature_temporal_admission(feature) == ("admitted", (1000, 3000))
    assert build_indexes([{"key": "aadr", "features": [feature]}])[
        "time_interval_feature_indexes"
    ] == [
        [1000, 1000, "aadr", 0],
        [3000, 3000, "aadr", 0],
    ]
    contradictory = feature | {"time_start_bp": 1200}
    assert feature_temporal_admission(contradictory) == ("refused", None)
    observed = run_node_json(
        "const TIME_HAS_DATA=true;let timeStartBp=1000;"
        "function timeWindowEndBp(){return timeStartBp;}"
        "function timeFilterUsesFullExtent(){return false;}"
        + template_block(
            "function finiteTimeValue", "function pointFeatureInTimeWindow"
        )
        + "\nconst feature="
        + json.dumps(feature)
        + ";const matches=[1000,2000,3000].map(value=>{timeStartBp=value;"
        "return featureInTimeWindow({applies_time_filter:true},feature);});"
        "console.log(JSON.stringify([matches,featureTimeAdmission({...feature,time_start_bp:1200})]));"
    )
    assert observed == [[True, False, True], {"status": "refused", "window": None}]


def test_locality_keeps_aadr_sample_claims_separate_in_browser_and_index() -> None:
    feature = _feature()
    feature["source_family"] = "aadr"
    support = feature["sample_chronologies"][0]
    support["chronology"].update(
        {
            "time_start_bp": 1000,
            "time_end_bp": 3000,
            "time_mean_bp": None,
            "precision_posture": "sample_coverage_envelope",
        }
    )
    support["source_date_claims"] = [
        {"younger_bp": 1000, "older_bp": 1000, "datasets": ["1240k"]},
        {"younger_bp": 3000, "older_bp": 3000, "datasets": ["ho"]},
    ]
    assert feature_occurrence_intervals(feature) == (
        (300, 310),
        (1000, 1000),
        (3000, 3000),
    )
    index = build_indexes([{"key": "aadr", "features": [feature]}])
    assert index["time_interval_feature_indexes"] == [
        [300, 310, "aadr", 0],
        [1000, 1000, "aadr", 0],
        [3000, 3000, "aadr", 0],
    ]
    observed = run_node_json(
        "const TIME_HAS_DATA=true;let timeStartBp=1000;function timeWindowEndBp(){return timeStartBp;}function timeFilterUsesFullExtent(){return false;}"
        + template_block(
            "function finiteTimeValue", "function pointFeatureInTimeWindow"
        )
        + "\nconst feature="
        + json.dumps(feature)
        + ";const matches=[1000,2000,3000].map(value=>{timeStartBp=value;return featureInTimeWindow({applies_time_filter:true},feature);});console.log(JSON.stringify(matches));"
    )
    assert observed == [True, False, True]


def test_locality_preserves_overlapping_claim_components_across_python_and_browser() -> (
    None
):
    feature = _feature()
    feature["source_family"] = "aadr"
    support = feature["sample_chronologies"][0]
    support["chronology"].update(
        {
            "time_start_bp": 1000,
            "time_end_bp": 3000,
            "time_mean_bp": 2000,
            "precision_posture": "sample_precise_interval",
        }
    )
    support["source_date_claims"] = [
        {"younger_bp": 1000, "older_bp": 2000, "datasets": ["1240k"]},
        {"younger_bp": 1500, "older_bp": 3000, "datasets": ["ho"]},
    ]
    assert feature_occurrence_intervals(feature) == (
        (300, 310),
        (1000, 2000),
        (1500, 3000),
    )
    index = build_indexes([{"key": "aadr", "features": [feature]}])
    assert index["time_interval_feature_indexes"] == [
        [300, 310, "aadr", 0],
        [1000, 3000, "aadr", 0],
    ]
    observed = run_node_json(
        "const TIME_HAS_DATA=true;let timeStartBp=1000;function timeWindowEndBp(){return timeStartBp;}function timeFilterUsesFullExtent(){return false;}"
        + template_block(
            "function finiteTimeValue", "function pointFeatureInTimeWindow"
        )
        + "\nconst feature="
        + json.dumps(feature)
        + ";const matches=[999,1000,1499,1500,2000,3000,3001].map(value=>{timeStartBp=value;return featureInTimeWindow({applies_time_filter:true},feature);});console.log(JSON.stringify([matches,featureTimeAdmission(feature)]));"
    )
    matches, admission = observed
    assert matches == [False, True, True, True, True, True, False]
    assert [(window["start"], window["end"]) for window in admission["windows"]] == [
        (1000, 2000),
        (1500, 3000),
        (300, 310),
    ]


def test_unresolved_overlapping_claims_are_not_promoted_to_numeric_support() -> None:
    feature = _feature()
    feature["source_family"] = "aadr"
    support = feature["sample_chronologies"][0]
    support["chronology"].update(
        {
            "time_start_bp": 1000,
            "time_end_bp": 3000,
            "time_mean_bp": None,
            "precision_posture": "unresolved",
        }
    )
    support["source_date_claims"] = [
        {"younger_bp": 1000, "older_bp": 2000, "datasets": ["1240k"]},
        {"younger_bp": 1500, "older_bp": 3000, "datasets": ["ho"]},
    ]
    assert feature_occurrence_intervals(feature) == ((300, 310),)
    observed = run_node_json(
        template_block("function finiteTimeValue", "function pointFeatureInTimeWindow")
        + "\nconsole.log(JSON.stringify(featureTimeAdmission("
        + json.dumps(feature)
        + ")));"
    )
    assert [(window["start"], window["end"]) for window in observed["windows"]] == [
        (300, 310)
    ]


def test_unresolved_claims_require_aadr_owner_in_python_and_browser() -> None:
    from bijux_pollenomics.reporting.adna.public_outputs.chronology_comparisons import (
        _sample_intervals,
    )

    feature = _feature()
    feature["source_family"] = "other"
    support = feature["sample_chronologies"][0]
    support["chronology"].update(
        {
            "time_start_bp": 1000,
            "time_end_bp": 3000,
            "time_mean_bp": None,
            "precision_posture": "unresolved",
        }
    )
    support["source_date_claims"] = [
        {"younger_bp": 1000, "older_bp": 2000, "datasets": ["1240k"]},
        {"younger_bp": 1500, "older_bp": 3000, "datasets": ["ho"]},
    ]
    assert feature_temporal_admission(feature) == ("refused", None)
    assert feature_occurrence_intervals(feature) == ()
    assert _sample_intervals(feature) == ([], False)
    observed = run_node_json(
        template_block("function finiteTimeValue", "function pointFeatureInTimeWindow")
        + "\nconsole.log(JSON.stringify(featureTimeAdmission("
        + json.dumps(feature)
        + ")));"
    )
    assert observed == {"status": "refused", "window": None}


@pytest.mark.parametrize(
    "failure",
    [
        "empty",
        "foreign-source",
        "wrong-envelope",
        "boolean",
        "missing-datasets",
        "disjoint-numeric",
        "duplicate",
    ],
)
def test_invalid_locality_aadr_claims_are_refused_in_python_and_browser(
    failure: str,
) -> None:
    feature = _feature()
    feature["source_family"] = "aadr"
    support = feature["sample_chronologies"][0]
    support["chronology"].update(
        {
            "time_start_bp": 1000,
            "time_end_bp": 3000,
            "time_mean_bp": None,
            "precision_posture": "sample_coverage_envelope",
        }
    )
    support["source_date_claims"] = [
        {"younger_bp": 1000, "older_bp": 1000, "datasets": ["1240k"]},
        {"younger_bp": 3000, "older_bp": 3000, "datasets": ["ho"]},
    ]
    if failure == "empty":
        support["source_date_claims"] = []
    elif failure == "foreign-source":
        feature["source_family"] = "other"
    elif failure == "wrong-envelope":
        support["chronology"]["time_start_bp"] = 900
    elif failure == "boolean":
        support["source_date_claims"][0]["younger_bp"] = True
    elif failure == "missing-datasets":
        support["source_date_claims"][0]["datasets"] = []
    elif failure == "disjoint-numeric":
        support["chronology"]["precision_posture"] = "sample_precise_interval"
    else:
        support["source_date_claims"].append(support["source_date_claims"][0].copy())
    assert feature_temporal_admission(feature) == ("refused", None)
    assert feature_occurrence_intervals(feature) == ()
    observed = run_node_json(
        template_block("function finiteTimeValue", "function pointFeatureInTimeWindow")
        + "\nconsole.log(JSON.stringify(featureTimeAdmission("
        + json.dumps(feature)
        + ")));"
    )
    assert observed == {"status": "refused", "window": None}
