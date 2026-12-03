"""Source chronology selection retains the status of unresolved model references."""

from __future__ import annotations

import json

import pytest

from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    build_age_claim,
)

from .support import BUILD, SNAPSHOT, derive, source_rows


@pytest.mark.parametrize("default_source_id", [None, "99"])
def test_unresolved_source_model_is_refused_after_claim_serialization(
    default_source_id: str | None,
) -> None:
    source = {
        "chronologyid": 99,
        "chronologyname": "Source model",
        "agetype": "Calendar years BP",
        "age": 110,
        "ageyounger": 100,
        "ageolder": 125,
    }
    orphans: list[dict[str, object]] = []
    claim = build_age_claim(
        source,
        occurrence=1,
        sample_id="sample-SE",
        dataset_id="dataset-SE",
        collection_unit_id="core-SE",
        site_id="site-SE",
        country_code="SE",
        default_source_id=default_source_id,
        chronology_ids_by_source={},
        source_snapshot_id=SNAPSHOT,
        build_id=BUILD,
        orphans=orphans,
    )
    assert [row["reason"] for row in orphans] == ["chronology_not_found"]
    assert claim["source_payload"] == source
    assert claim["chronology_reference_status"] == "source_chronology_not_found"
    rows = source_rows()
    rows["chronologies"] = [json.loads(json.dumps(claim))]

    result = derive(rows)

    assert not result.nodes
    assert [row.reason_code for row in result.admission_refusals] == [
        "invalid_source_chronology_reference"
    ]
    legacy = dict(rows["chronologies"][0])
    del legacy["chronology_reference_status"]
    rows["chronologies"] = [legacy]
    legacy_result = derive(rows)
    assert not legacy_result.nodes
    assert [row.reason_code for row in legacy_result.admission_refusals] == [
        "invalid_source_chronology_reference"
    ]


@pytest.mark.parametrize("model_reference", [None, 99])
def test_absent_and_resolved_model_references_remain_selectable(
    model_reference: int | None,
) -> None:
    orphans: list[dict[str, object]] = []
    claim = build_age_claim(
        {
            "chronologyid": model_reference,
            "agetype": "Calendar years BP",
            "age": 110,
            "ageyounger": 100,
            "ageolder": 125,
        },
        occurrence=1,
        sample_id="sample-SE",
        dataset_id="dataset-SE",
        collection_unit_id="core-SE",
        site_id="site-SE",
        country_code="SE",
        default_source_id=None,
        chronology_ids_by_source={"99": "neotoma:chronology:core-SE:99"},
        source_snapshot_id=SNAPSHOT,
        build_id=BUILD,
        orphans=orphans,
    )
    rows = source_rows()
    rows["chronologies"] = [json.loads(json.dumps(claim))]
    result = derive(rows)

    assert not orphans
    assert len(result.nodes) == 3
    assert not result.admission_refusals
