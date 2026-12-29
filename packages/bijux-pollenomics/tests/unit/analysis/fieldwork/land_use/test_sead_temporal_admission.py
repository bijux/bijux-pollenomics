"""Fieldwork temporal joins retain source-site and refusal accounting."""

from __future__ import annotations

from copy import deepcopy
import csv
from pathlib import Path

from bijux_pollenomics.analysis.fieldwork import land_use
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
    features = [good, same_site, unknown_site, refused, conflict, no_semantics]
    original = deepcopy(features)
    payload, rendered = _synthesis(grid, _target(14.5, 56.5), sead_features=features)
    row = payload["rows"][0]
    assert row["sead_temporal_record_count_20km"] == 3
    assert row["sead_site_count_20km"] == 1
    assert row["sead_unresolved_site_group_count_20km"] == 1
    assert row["sead_refused_temporal_group_count_20km"] == 2
    assert row["sead_contextual_temporal_group_count_20km"] == 1
    exclusions = payload["sead_temporal_exclusions"]
    assert [(item["record_id"], item["status"]) for item in exclusions] == [
        ("refused-record", "refused"),
        ("conflict-record", "refused"),
        ("unknown-record", "contextual"),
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
