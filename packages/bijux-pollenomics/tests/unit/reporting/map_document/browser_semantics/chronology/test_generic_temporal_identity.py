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
