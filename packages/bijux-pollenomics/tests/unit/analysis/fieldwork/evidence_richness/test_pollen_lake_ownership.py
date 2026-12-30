"""Pollen records and qualified registry lakes have distinct cardinalities."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness.candidates.pollen_ownership import (
    qualify_pollen_lake_owners,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness.models import _PointEvidence
from bijux_pollenomics.analysis.fieldwork.evidence_richness.scoring import (
    _build_raw_band_metrics,
)
from bijux_pollenomics.collection.contracts.models import ContextPointRecord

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
