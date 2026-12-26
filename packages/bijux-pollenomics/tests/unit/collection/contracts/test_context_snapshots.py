"""Context records and projections own independent nested evidence snapshots."""

from copy import deepcopy
from dataclasses import asdict, replace
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.analysis.fieldwork.ranking import _admitted_context_intervals
from bijux_pollenomics.collection.contracts.models import ContextPointRecord
from bijux_pollenomics.collection.contracts.occurrence_chronology import (
    ContextOccurrenceSupport,
)
from bijux_pollenomics.collection.exports import (
    write_context_points_csv,
    write_context_points_geojson,
)
from bijux_pollenomics.collection.exports.context_points import context_points_geojson


def _semantics() -> dict[str, Any]:
    return {
        "schema_version": "temporal-semantics.v1",
        "comparability_posture": "numeric_interval",
        "time_start_bp": 0,
        "time_end_bp": 100,
        "evidence_class": "controlled_dated_observation",
        "details": {"labels": ["source claim"]},
    }


def _labels(value: object) -> list[str]:
    """Narrow the fixture while preserving the list whose ownership is tested."""
    assert isinstance(value, dict)
    labels = value["labels"]
    assert isinstance(labels, list) and all(isinstance(label, str) for label in labels)
    return cast(list[str], labels)


def _record(**kwargs: Any) -> ContextPointRecord:
    return ContextPointRecord(
        source="controlled",
        layer_key="controlled-observations",
        layer_label="Controlled observations",
        category="context",
        country="Sweden",
        record_id="one",
        name="Controlled site",
        latitude=59,
        longitude=18,
        geometry_type="Point",
        subtitle="",
        description="",
        source_url="",
        record_count=1,
        popup_rows=(),
        time_start_bp=0,
        time_end_bp=100,
        **kwargs,
    )


def _exports(
    tmp_path: Path, record: ContextPointRecord, name: str
) -> tuple[bytes, bytes]:
    csv_path, json_path = tmp_path / f"{name}.csv", tmp_path / f"{name}.geojson"
    write_context_points_csv(csv_path, [record])
    write_context_points_geojson(json_path, [record])
    return csv_path.read_bytes(), json_path.read_bytes()


def test_caller_mutation_cannot_change_capture_serialization_or_temporal_decision(
    tmp_path: Path,
) -> None:
    semantics = _semantics()
    source = {"temporal_semantics": semantics, "native": {"labels": ["reported"]}}
    record = _record(temporal_semantics=semantics, source_record=source)
    captured = asdict(record)
    intervals = _admitted_context_intervals(record)
    assert intervals
    serialized = _exports(tmp_path, record, "before")
    semantics["comparability_posture"] = "refused"
    semantics["details"]["labels"].append("caller edit")
    source["native"]["labels"].append("changed source")
    assert asdict(record) == captured
    assert _admitted_context_intervals(record) == intervals
    assert _exports(tmp_path, record, "after") == serialized


def test_shared_input_does_not_share_mutable_state_between_records() -> None:
    semantics = _semantics()
    first = _record(temporal_semantics=semantics)
    second = _record(temporal_semantics=semantics)
    expected = asdict(second)
    assert first.temporal_semantics is not None
    _labels(first.temporal_semantics["details"]).append("record-owned edit")
    assert asdict(second) == expected
    assert semantics == _semantics()


def test_replacement_takes_an_independent_capture() -> None:
    original = _record(
        temporal_semantics=_semantics(), source_record={"native": {"labels": []}}
    )
    replacement = replace(original, record_id="replacement")
    expected = asdict(replacement)
    assert (
        original.temporal_semantics is not None and original.source_record is not None
    )
    original.temporal_semantics["comparability_posture"] = "refused"
    _labels(original.source_record["native"]).append("record-owned edit")
    assert asdict(replacement) == expected
    alternate = _semantics()
    replaced_again = replace(original, temporal_semantics=alternate)
    alternate["details"]["labels"].append("caller edit")
    assert replaced_again.temporal_semantics == _semantics()


def test_occurrence_component_is_captured_independently_of_caller_and_replacement() -> (
    None
):
    support = ContextOccurrenceSupport("native-one", 0, 100, _semantics())
    record = _record(occurrence_supports=(support,))
    replacement = replace(record, record_id="replacement")
    expected = asdict(record)
    intervals = _admitted_context_intervals(record)
    assert intervals
    support.temporal_semantics["comparability_posture"] = "refused"
    _labels(support.temporal_semantics["details"]).append("caller edit")
    assert asdict(record) == expected
    assert _admitted_context_intervals(record) == intervals
    assert record.occurrence_supports is not None
    record.occurrence_supports[0].temporal_semantics["comparability_posture"] = (
        "refused"
    )
    assert _admitted_context_intervals(replacement) == intervals


def test_returned_geojson_can_be_edited_without_changing_record() -> None:
    record = _record(temporal_semantics=_semantics())
    expected = asdict(record)
    projected: Any = context_points_geojson([record])
    baseline = json.dumps(projected, sort_keys=True)
    projected["features"][0]["properties"]["temporal_semantics"][
        "comparability_posture"
    ] = "refused"
    projected["features"][0]["properties"]["temporal_semantics"]["details"][
        "labels"
    ].append("projection edit")
    assert asdict(record) == expected
    assert json.dumps(context_points_geojson([record]), sort_keys=True) == baseline


@pytest.mark.parametrize("semantics", [None, {}])
def test_absent_and_empty_semantics_retain_their_own_meaning(semantics: Any) -> None:
    record = _record(temporal_semantics=semantics)
    assert record.temporal_semantics == deepcopy(semantics)
    assert _admitted_context_intervals(record) == ()
