"""Pollen records and qualified registry lakes have distinct cardinalities."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness.candidates.pollen_ownership import (
    qualify_pollen_lake_owners,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness.models import (
    LakeEvidenceSourceAnchor,
    _PointEvidence,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness.scoring import (
    _build_raw_band_metrics,
)
from bijux_pollenomics.collection.contracts.models import ContextPointRecord
from bijux_pollenomics.collection.contracts.occurrence_chronology import (
    ContextOccurrenceSupport,
)

from ..lake_fieldwork_preparation.support import _candidate


def point(identifier: str, latitude: float) -> ContextPointRecord:
    return ContextPointRecord(
        source="test",
        layer_key="pollen",
        layer_label="pollen",
        category="pollen",
        country="Sweden",
        record_id=identifier,
        name="lake",
        latitude=latitude,
        longitude=15.0,
        geometry_type="Point",
        subtitle="",
        description="",
        source_url="",
        record_count=1,
        popup_rows=(),
    )


def test_distinct_neighbor_owners_exclude_self_and_pollen_is_one_family() -> None:
    candidate = _candidate(
        lake_name="Alpha",
        lake_label="Alpha",
        latitude=60,
        longitude=15,
        ambiguity_flags=(),
        direct_pollen_source_count=1,
    )
    records = (
        point("self", 60),
        point("one", 60.01),
        point("two", 60.01),
        point("three", 60.02),
    )
    human = (
        _PointEvidence(latitude=60, longitude=15, source_locality_key=("study", "1")),
    )

    def metrics(owners):
        return _build_raw_band_metrics(
            candidate,
            (candidate,),
            human,
            (),
            (),
            (),
            radius_km=10,
            pollen_points=records,
            pollen_lake_owners=owners,
        )

    repeated = metrics(
        (
            (candidate.lake_registry_id, records[0]),
            ("lake-b", records[1]),
            ("lake-b", records[2]),
        )
    )
    assert repeated["nearby_pollen_lake_count"] == 1
    assert repeated["evidence_family_count"] == 2
    distinct = metrics(
        (
            (candidate.lake_registry_id, records[0]),
            ("lake-b", records[1]),
            ("lake-b", records[2]),
            ("lake-c", records[3]),
        )
    )
    assert distinct["nearby_pollen_lake_count"] == 2
    assert distinct["evidence_family_count"] == 2
    with pytest.raises(ValueError, match="ownership"):
        _build_raw_band_metrics(
            candidate,
            (candidate,),
            human,
            (),
            (),
            (),
            radius_km=10,
            pollen_points=records,
        )


def test_record_and_lake_counts_use_admitted_owned_occurrences() -> None:
    candidate = _candidate(
        lake_name="Alpha",
        lake_label="Alpha",
        latitude=60,
        longitude=15,
        ambiguity_flags=(),
        direct_pollen_source_count=0,
    )
    semantics = {
        "comparability_posture": "numeric_interval",
        "time_start_bp": 100,
        "time_end_bp": 200,
        "time_mean_bp": 150,
        "precision_posture": "sample_interval",
    }
    support = (
        ContextOccurrenceSupport("first", 100, 200, semantics),
        ContextOccurrenceSupport("second", 100, 200, semantics),
    )
    records = tuple(
        replace(point(identifier, 60.01), occurrence_supports=owned)
        for identifier, owned in (
            ("one", support),
            ("two", support),
            ("undated", ()),
            ("three", support),
        )
    )
    records = (replace(records[0], record_count=5), *records[1:])
    human = (
        _PointEvidence(
            latitude=60,
            longitude=15,
            time_start_bp=100,
            time_end_bp=200,
            temporal_semantics=semantics,
        ),
    )

    def metrics(owners):
        return _build_raw_band_metrics(
            candidate,
            (candidate,),
            human,
            (),
            (),
            (),
            radius_km=10,
            pollen_points=records,
            pollen_lake_owners=owners,
        )

    one_lake = metrics((("b", records[0]), ("b", records[1]), ("b", records[2])))
    assert one_lake["nearby_pollen_record_count"] == 3
    assert one_lake["time_aware_pollen_record_count"] == 2
    assert one_lake["time_aware_pollen_lake_count"] == 1
    assert one_lake["human_overlap_pollen_record_count"] == 2
    assert one_lake["human_overlap_pollen_lake_count"] == 1
    two_lakes = metrics(
        (("b", records[0]), ("b", records[1]), ("b", records[2]), ("c", records[3]))
    )
    assert two_lakes["time_aware_pollen_record_count"] == 3
    assert two_lakes["time_aware_pollen_lake_count"] == 2
    assert two_lakes["human_overlap_pollen_record_count"] == 3
    assert two_lakes["human_overlap_pollen_lake_count"] == 2
    repeated_record = metrics((("b", records[0]), ("b", records[0])))
    assert repeated_record["nearby_pollen_record_count"] == 1
    assert repeated_record["time_aware_pollen_record_count"] == 1
    distinct_point = replace(records[0], latitude=60.02)
    different_coordinates = metrics((("b", records[0]), ("c", distinct_point)))
    assert different_coordinates["nearby_pollen_record_count"] == 2
    assert different_coordinates["time_aware_pollen_lake_count"] == 2
    beyond_band = replace(records[0], latitude=61.0)
    outside = metrics((("b", records[0]), ("c", beyond_band)))
    assert outside["nearby_pollen_record_count"] == 1
    assert outside["time_aware_pollen_lake_count"] == 1
    with pytest.raises(ValueError, match="Conflicting source record"):
        metrics((("b", records[0]), ("c", records[0])))
    with pytest.raises(ValueError, match="Conflicting source record"):
        metrics(((candidate.lake_registry_id, records[0]), ("b", records[0])))
    with pytest.raises(ValueError, match="Conflicting source record"):
        metrics((("b", records[0]), ("b", replace(records[0], time_start_bp=42))))
    with pytest.raises(ValueError, match="require identities"):
        metrics((("", records[0]),))
    with pytest.raises(ValueError, match="require identities"):
        metrics((("b", replace(records[0], record_id="")),))


def test_candidate_branch_reports_record_and_candidate_counts_separately() -> None:
    candidate = _candidate(
        lake_name="Alpha",
        lake_label="Alpha",
        latitude=60,
        longitude=15,
        ambiguity_flags=(),
        direct_pollen_source_count=0,
    )
    semantics = {
        "comparability_posture": "numeric_interval",
        "time_start_bp": 100,
        "time_end_bp": 200,
        "time_mean_bp": 150,
        "precision_posture": "sample_interval",
    }
    anchor = LakeEvidenceSourceAnchor(
        source_record="pollen:one",
        source_name="Beta",
        source_layer_key="pollen",
        latitude=60.01,
        longitude=15,
        source_url="",
        time_start_bp=100,
        time_end_bp=200,
        time_mean_bp=150,
        temporal_semantics=semantics,
    )
    neighbor = replace(
        candidate,
        lake_name="Beta",
        lake_token="beta",
        latitude=60.01,
        time_aware_direct_pollen_records=2,
        supporting_source_points=(anchor, replace(anchor, source_record="pollen:two")),
    )
    human = (
        _PointEvidence(
            latitude=60,
            longitude=15,
            time_start_bp=100,
            time_end_bp=200,
            temporal_semantics=semantics,
        ),
    )
    values = _build_raw_band_metrics(
        candidate,
        (candidate, neighbor),
        human,
        (),
        (),
        (),
        radius_km=10,
    )
    assert values["nearby_pollen_record_count"] == 2
    assert values["time_aware_pollen_record_count"] == 2
    assert values["time_aware_pollen_lake_count"] == 1
    assert values["human_overlap_pollen_record_count"] == 2
    assert values["human_overlap_pollen_lake_count"] == 1
    assert values["time_aware_pollen_site_count"] == 1


def test_ambiguous_and_unmatched_associations_are_not_counted_as_lakes() -> None:
    lake_a = SimpleNamespace(
        latitude=60.0, longitude=15.0, name_key="lake", lake_registry_id="a"
    )
    lake_b = SimpleNamespace(
        latitude=60.0, longitude=15.0, name_key="lake", lake_registry_id="b"
    )
    records = (point("match", 60), point("unmatched", 61))
    owners, counts = qualify_pollen_lake_owners((lake_a,), records)
    assert [owner for owner, _ in owners] == ["a"]
    assert counts == {"qualified_records": 1, "unmatched_records": 1}
    owners, counts = qualify_pollen_lake_owners((lake_a, lake_b), records)
    assert owners == ()
    assert counts == {"ambiguous_records": 1, "unmatched_records": 1}


def test_wetland_and_ambiguous_points_do_not_become_lake_associations() -> None:
    lake = SimpleNamespace(
        latitude=60.0, longitude=15.0, name_key="lake", lake_registry_id="a"
    )
    wetland = replace(point("bog", 60), name="Marsh", description="wetland")
    unknown = replace(point("unknown", 60), name="Unnamed site", description="")
    owners, counts = qualify_pollen_lake_owners((lake,), (wetland, unknown))
    assert owners == ()
    assert counts == {"non_lake_records": 2}
