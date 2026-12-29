"""Fieldwork temporal joins retain source-site and refusal accounting."""

from __future__ import annotations

from copy import deepcopy
import csv
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.fieldwork import land_use
from bijux_pollenomics.analysis.fieldwork.land_use.context import (
    overlapping_geojson_context,
)
from tests.unit.analysis.fieldwork.land_use.test_grid_boundary_ownership import (
    _retained,
    _synthesis,
    _target,
)

SITE = "d80ee0d3-1156-4535-8741-752d87565743"


def _point(*, site: str | None = SITE) -> dict[str, object]:
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [14.5, 56.5]},
        "properties": {
            "source": "SEAD",
            "layer_key": "sead-temporal-evidence",
            "source_url": "https://browser.sead.se/site/3833",
            "site_uuid": site,
            "time_start_bp": 70,
            "time_end_bp": 70,
            "temporal_semantics": {
                "schema_version": "temporal-semantics.v1",
                "comparability_posture": "numeric_interval",
                "refusal_reason_code": "",
                "time_start_bp": 70,
                "time_end_bp": 70,
            },
        },
    }


@pytest.mark.parametrize("reference", [None, "", "absent"])
def test_legacy_comparator_refuses_unknown_source_reference(
    reference: str | None,
) -> None:
    feature = _point()
    if reference == "absent":
        del feature["properties"]["source_url"]
    else:
        feature["properties"]["source_url"] = reference
    with pytest.raises(ValueError, match="source reference is unavailable"):
        overlapping_geojson_context(
            target=_target(14.5, 56.5),
            features=[feature],
            time_start_bp=0,
            time_end_bp=100,
            within_radius=lambda *a, **k: True,
            intervals_overlap=lambda *a: True,
        )


@pytest.mark.parametrize("reference", [None, "", "absent"])
def test_current_synthesis_audits_missing_reference_with_known_site(reference) -> None:
    grid = [
        row
        for row in _retained()
        if row["properties"].get("record_id") == "937075:830:0-100-bp"
    ]
    feature = _point()
    feature["properties"]["record_id"] = "source-without-reference"
    if reference == "absent":
        del feature["properties"]["source_url"]
    else:
        feature["properties"]["source_url"] = reference
    payload, _ = _synthesis(grid, _target(14.5, 56.5), sead_features=[feature])
    assert payload["rows"][0]["sead_temporal_record_count_20km"] == 0
    assert payload["rows"][0]["sead_site_count_20km"] == 0
    assert payload["rows"][0]["sead_refused_source_group_count_20km"] == 1
    assert payload["sead_excluded_groups"] == [
        {
            "record_id": "source-without-reference",
            "site_uuid": SITE,
            "status": "source_identity_refused",
            "reason": "source_reference_unavailable",
        }
    ]


def test_real_synthesis_keeps_refused_and_unknown_site_groups_auditable(
    tmp_path: Path,
) -> None:
    grid = [
        row
        for row in _retained()
        if row["properties"].get("record_id") == "937075:830:0-100-bp"
    ]
    good = _point()
    same_site = _point()
    unknown_site = _point(site=None)
    refused = _point()
    refused["properties"]["record_id"] = "refused-record"
    refused["properties"]["temporal_semantics"]["refusal_reason_code"] = (
        "conflicting_temporal_bounds"
    )
    conflict = _point()
    conflict["properties"]["record_id"] = "conflict-record"
    conflict["properties"]["temporal_semantics"]["time_start_bp"] = 80
    no_semantics = _point()
    no_semantics["properties"]["record_id"] = "unknown-record"
    del no_semantics["properties"]["temporal_semantics"]
    wrong_source = _point()
    wrong_source["properties"]["source"] = "other"
    wrong_source["properties"]["record_id"] = "wrong-source"
    features = [
        good,
        same_site,
        unknown_site,
        refused,
        conflict,
        no_semantics,
        wrong_source,
    ]
    original = deepcopy(features)
    payload, rendered = _synthesis(grid, _target(14.5, 56.5), sead_features=features)
    row = payload["rows"][0]
    assert row["sead_temporal_record_count_20km"] == 3
    assert row["sead_site_count_20km"] == 1
    assert row["sead_unresolved_site_group_count_20km"] == 1
    assert row["sead_refused_temporal_group_count_20km"] == 2
    assert row["sead_contextual_temporal_group_count_20km"] == 1
    assert row["sead_refused_source_group_count_20km"] == 1
    exclusions = payload["sead_excluded_groups"]
    assert [(item["record_id"], item["status"]) for item in exclusions] == [
        ("refused-record", "refused"),
        ("conflict-record", "refused"),
        ("unknown-record", "contextual"),
        ("wrong-source", "source_identity_refused"),
    ]
    assert exclusions[0]["reason"] == "conflicting_temporal_bounds"
    assert "not independently verified physical localities" in rendered
    output = tmp_path / "fieldwork.csv"
    land_use.write_sweden_land_use_synthesis_csv(output, payload)
    with output.open(newline="") as stream:
        saved = next(csv.DictReader(stream))
    assert saved["sead_refused_temporal_group_count_20km"] == "2"
    assert saved["sead_unresolved_site_group_count_20km"] == "1"
    assert features == original


def test_real_synthesis_includes_both_window_boundaries_only() -> None:
    grid = [
        row
        for row in _retained()
        if row["properties"].get("record_id") == "937075:830:0-100-bp"
    ]
    points = []
    for year in (0, 100, 101):
        point = _point()
        properties = point["properties"]
        properties["time_start_bp"] = properties["time_end_bp"] = year
        semantics = properties["temporal_semantics"]
        semantics["time_start_bp"] = semantics["time_end_bp"] = year
        points.append(point)
    payload, _ = _synthesis(grid, _target(14.5, 56.5), sead_features=points)
    assert payload["rows"][0]["sead_temporal_record_count_20km"] == 2
    assert payload["rows"][0]["sead_site_count_20km"] == 1


@pytest.mark.parametrize(
    "geometry",
    [
        None,
        {"type": "Point", "coordinates": [True, 56.5]},
        {"type": "Point", "coordinates": [float("nan"), 56.5]},
    ],
)
def test_real_synthesis_refuses_unresolved_source_point(geometry: object) -> None:
    grid = [
        row
        for row in _retained()
        if row["properties"].get("record_id") == "937075:830:0-100-bp"
    ]
    feature = _point()
    feature["geometry"] = geometry
    with pytest.raises(ValueError, match="SEAD source point is unresolved"):
        _synthesis(grid, _target(14.5, 56.5), sead_features=[feature])
