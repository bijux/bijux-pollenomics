"""Direct fieldwork export uses admitted member support rather than flat coverage."""

import csv
from dataclasses import replace
import json
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness.temporal import (
    _time_aware_ratio,
)
from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.csv_exports import (
    write_lake_evidence_richness_registry_csv,
    write_lake_evidence_richness_scenario_csv,
)
from bijux_pollenomics.collection.contracts.occurrence_chronology import (
    ContextOccurrenceSupport,
)
from tests.unit.analysis.fieldwork.lake_fieldwork_preparation.support import _report
from tests.unit.analysis.fieldwork.occurrence_chronology.support import (
    _context,
    _semantics,
)


@pytest.mark.parametrize("with_member", [False, True])
def test_owned_occurrence_agrees_between_scoring_and_direct_export(
    tmp_path: Path,
    with_member: bool,
) -> None:
    semantics = _semantics("individual_source_date", "source_numeric_interval")
    point = _context(semantics, layer="landclim-sites")
    assert point.time_start_bp is not None and point.time_end_bp is not None
    start, end = point.time_start_bp, point.time_end_bp
    if with_member:
        point = replace(
            point,
            time_start_bp=None,
            time_end_bp=None,
            time_mean_bp=None,
            temporal_semantics=None,
            occurrence_supports=(
                ContextOccurrenceSupport("source-sample", start, end, semantics),
            ),
        )
    else:
        point = replace(point, occurrence_supports=())

    report = _report()
    first = report.assessments[0]
    anchor = replace(
        first.candidate.supporting_source_points[0],
        source_layer_key=point.layer_key,
        time_start_bp=point.time_start_bp,
        time_end_bp=point.time_end_bp,
        time_mean_bp=point.time_mean_bp,
        temporal_semantics=point.temporal_semantics,
        occurrence_supports=point.occurrence_supports,
    )
    assessment = replace(
        first, candidate=replace(first.candidate, supporting_source_points=(anchor,))
    )
    path = tmp_path / "registry.csv"
    write_lake_evidence_richness_registry_csv(
        path, replace(report, assessments=(assessment,))
    )
    with path.open(encoding="utf-8", newline="") as stream:
        exported = json.loads(
            next(csv.DictReader(stream))["direct_pollen_temporal_evidence"]
        )
    assert len(exported) == _time_aware_ratio((point,)) == int(with_member)
    if with_member:
        (row,) = exported
        assert (row["time_start_bp"], row["time_end_bp"]) == (start, end)
        assert "occurrence_supports" not in row
        assert "source-sample" not in json.dumps(row)


def test_disjoint_direct_intervals_reach_the_atlas_without_merging_source_owners(
    tmp_path: Path,
) -> None:
    from typing import cast

    from bijux_pollenomics.reporting.bundles.sweden_lake_layers import (
        _build_feature_collection,
    )
    from bijux_pollenomics.reporting.map_document.temporal_admission import (
        feature_temporal_admission,
    )

    def support(name: str, start: int, end: int) -> ContextOccurrenceSupport:
        semantics = _semantics("individual_source_date", "source_numeric_interval")
        semantics.update(time_start_bp=start, time_end_bp=end, time_mean_bp=None)
        return ContextOccurrenceSupport(name, start, end, semantics)

    members = (
        support("restricted-member-old", 300, 310),
        support("restricted-member-young", 100, 110),
        support("restricted-member-repeated", 100, 110),
    )
    point = replace(
        _context(_semantics("individual_source_date", "source_numeric_interval")),
        time_start_bp=None,
        time_end_bp=None,
        time_mean_bp=None,
        temporal_semantics=None,
        occurrence_supports=members,
    )
    assert _time_aware_ratio((point,)) == 1.0
    report = _report()
    first = report.assessments[0]
    anchor = replace(
        first.candidate.supporting_source_points[0],
        time_start_bp=None,
        time_end_bp=None,
        time_mean_bp=None,
        temporal_semantics=None,
        occurrence_supports=members,
    )
    assessment = replace(
        first,
        candidate=replace(
            first.candidate,
            temporal_context_points=(),
            supporting_source_points=(anchor,),
        ),
    )
    path = tmp_path / "registry.csv"
    write_lake_evidence_richness_registry_csv(
        path, replace(report, assessments=(assessment,))
    )
    with path.open(encoding="utf-8", newline="") as stream:
        row = next(csv.DictReader(stream))
    direct = json.loads(row["direct_pollen_temporal_evidence"])
    assert row["temporal_context_evidence"] == "[]"
    assert {item["source_record"] for item in direct} == {anchor.source_record}
    assert "restricted-member" not in row["direct_pollen_temporal_evidence"]

    scenario = tmp_path / "scenarios.csv"
    write_lake_evidence_richness_scenario_csv(
        scenario, replace(report, assessments=(assessment,))
    )
    with scenario.open(encoding="utf-8", newline="") as stream:
        scenario_row = next(
            item
            for item in csv.DictReader(stream)
            if item["scenario_key"] == "aggregate"
        )
    collection = _build_feature_collection(
        rows=[scenario_row], scenario_key="aggregate"
    )
    features = cast(list[dict[str, object]], collection["features"])
    properties = [
        cast(dict[str, object], feature["properties"]) for feature in features
    ]
    assert len({feature["record_id"] for feature in properties}) == len(properties) == 2
    assert {
        (feature["time_start_bp"], feature["time_end_bp"]) for feature in properties
    } == {(100, 110), (300, 310)}
    for feature in properties:
        posture, interval = feature_temporal_admission(feature)
        assert posture == "admitted"
        assert interval is not None and not interval[0] <= 200 <= interval[1]


@pytest.mark.parametrize(
    ("mean", "declared_mean", "admitted_mean"),
    [(None, None, None), (None, 3000, None), (6001, 6001, None), (3000, 3000, 3000)],
)
@pytest.mark.parametrize("label", ["6001 BP", "2500–3500 BP"])
def test_direct_source_labels_follow_admitted_bounds_in_exports_and_popups(
    tmp_path: Path,
    mean: int | None,
    declared_mean: int | None,
    admitted_mean: int | None,
    label: str,
) -> None:
    from bijux_pollenomics.analysis.review.fieldwork.lake_evidence_richness_packets.candidate_features import (
        _build_candidate_features,
    )
    from bijux_pollenomics.reporting.bundles.sweden_lake_layers import (
        _parse_temporal_evidence,
        _temporal_popup_rows,
    )
    from bijux_pollenomics.reporting.context.time import feature_time_payload

    report = _report()
    first = report.assessments[0]
    semantics = _semantics("individual_source_date", "source_numeric_interval")
    semantics["time_mean_bp"] = declared_mean
    anchor = replace(
        first.candidate.supporting_source_points[0],
        source_layer_key="landclim-sites",
        time_start_bp=2500,
        time_end_bp=3500,
        time_mean_bp=mean,
        time_label=label,
        temporal_semantics=semantics,
        occurrence_supports=None,
    )
    candidate = replace(
        first.candidate, supporting_source_points=(anchor,), temporal_context_points=()
    )
    assessment = replace(first, candidate=candidate)
    expected_label = "2500–3500 BP"
    (feature,) = _build_candidate_features(assessment)
    properties = feature["properties"]
    assert properties["time_label"] == expected_label
    assert properties["time_mean_bp"] == admitted_mean
    normalized = feature_time_payload(properties)
    assert normalized["time_mean_bp"] == admitted_mean
    assert feature_time_payload(normalized)["time_mean_bp"] == admitted_mean
    assert any(
        expected_label in row["value"]
        for row in properties["popup_rows"]
        if row["label"] == "Temporal support"
    )
    path = tmp_path / "registry.csv"
    write_lake_evidence_richness_registry_csv(
        path, replace(report, assessments=(assessment,))
    )
    with path.open(encoding="utf-8", newline="") as stream:
        csv_row = next(csv.DictReader(stream))
    (exported,) = json.loads(csv_row["direct_pollen_temporal_evidence"])
    assert exported["time_label"] == expected_label
    assert exported["time_mean_bp"] == admitted_mean
    assert feature_time_payload(exported)["time_mean_bp"] == admitted_mean
    assert expected_label in _temporal_popup_rows(exported)[0]["value"]
    (reader_row,) = _parse_temporal_evidence(csv_row)
    assert reader_row["time_label"] == expected_label
    assert reader_row["time_mean_bp"] == admitted_mean
    assert anchor.time_label == label
