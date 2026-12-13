"""Browser filtering honors the same declared bounds as Python admission."""

from __future__ import annotations

import json

import pytest

from bijux_pollenomics.reporting.map_document.temporal_admission import (
    feature_temporal_admission,
)

from ..support import run_node_json, template_block


@pytest.mark.parametrize(
    ("flat", "expected_status", "window_start", "visible"),
    [
        pytest.param(
            {"time_start_bp": 100, "time_end_bp": 120},
            "admitted",
            100,
            True,
            id="matching-interval",
        ),
        pytest.param(
            {"time_mean_bp": 110}, "admitted", 110, True, id="contained-point"
        ),
        pytest.param(
            {"time_start_bp": 500, "time_end_bp": 520},
            "refused",
            500,
            False,
            id="contradictory-interval",
        ),
        pytest.param(
            {"time_mean_bp": 500}, "refused", 500, False, id="contradictory-point"
        ),
    ],
)
def test_browser_refuses_flat_dates_that_contradict_declared_support(
    flat: dict[str, int], expected_status: str, window_start: int, visible: bool
) -> None:
    feature = {
        "temporal_semantics": {
            "schema_version": "temporal-semantics.v1",
            "comparability_posture": "numeric_interval",
            "time_start_bp": 100,
            "time_end_bp": 120,
        },
        **flat,
    }
    source = template_block(
        "function finiteTimeValue", "function pointFeatureInTimeWindow"
    )
    observed = run_node_json(
        f"const TIME_HAS_DATA=true;let timeStartBp={window_start};"
        "function timeWindowEndBp(){return timeStartBp+20;}"
        "function timeFilterUsesFullExtent(){return false;}"
        + source
        + "\nconst feature="
        + json.dumps(feature)
        + ";console.log(JSON.stringify({admission:featureTimeAdmission(feature),"
        "visible:featureInTimeWindow({applies_time_filter:true},feature)}));"
    )
    assert feature_temporal_admission(feature)[0] == expected_status
    assert observed["admission"]["status"] == (
        "valid" if expected_status == "admitted" else "refused"
    )
    assert observed["visible"] is visible


def test_partial_sead_period_stays_contextual_in_display_and_time_filter() -> None:
    from dataclasses import asdict

    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.chronology_records import (
        _build_relative_period_row,
    )
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
        refresh_sead_repository_rows,
    )
    from bijux_pollenomics.collection.sources.sead.collection import normalize_sead_rows
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_claims import (
        normalize_sead_chronology_claims,
    )

    period = _build_relative_period_row(
        {"relative_date_id": 7, "relative_age_id": 390},
        site_id=1,
        relative_age={
            "label": "Quaternary",
            "cal_age_younger": None,
            "cal_age_older": 2700000,
        },
        method={},
        uncertainty={},
        relation_identity={},
    )
    site = {
        "site_id": 1,
        "site_uuid": "site-1",
        "site_name": "Example",
        "latitude_dd": 59.0,
        "longitude_dd": 18.0,
        "relative_period_rows": [period],
    }
    refresh_sead_repository_rows([site])
    boundaries = {
        "Sweden": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [[10, 55], [25, 55], [25, 70], [10, 70], [10, 55]]
                        ],
                    },
                    "properties": {"name": "Sweden"},
                }
            ],
        }
    }
    [point] = normalize_sead_rows([site], country_boundaries=boundaries)
    assert (point.time_start_bp, point.time_end_bp) == (None, None)
    assert ("Original period labels", "Quaternary") in point.popup_rows
    feature = asdict(point)
    assert feature_temporal_admission(feature) == ("contextual", None)
    [claim] = normalize_sead_chronology_claims(
        [site], provenance_record_id="fixture", build_id="fixture"
    )
    assert claim["source_record_id"] == "7"
    assert claim["comparability_status"] == "context_only"
    source = template_block(
        "function finiteTimeValue", "function pointFeatureInTimeWindow"
    )
    observed = run_node_json(
        "const TIME_HAS_DATA=true;let timeStartBp=2700000;"
        "function timeWindowEndBp(){return timeStartBp+20;}"
        "function timeFilterUsesFullExtent(){return false;}"
        + source
        + "\nconst feature="
        + json.dumps(feature)
        + ";console.log(JSON.stringify({admission:featureTimeAdmission(feature),"
        "visible:featureInTimeWindow({applies_time_filter:true},feature)}));"
    )
    assert observed["admission"] == {"status": "contextual", "window": None}
    assert observed["visible"] is False
