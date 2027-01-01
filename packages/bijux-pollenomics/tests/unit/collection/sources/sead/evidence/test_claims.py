from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest

from bijux_pollenomics.collection.sources.sead.collection import (
    SEAD_GOVERNED_ACQUISITION_ID,
)
from bijux_pollenomics.collection.sources.sead.evidence import claims as claims_module
from bijux_pollenomics.collection.sources.sead.evidence.claims import (
    build_sead_chronology_claim_bundle,
    write_sead_chronology_claim_bundle,
)
from bijux_pollenomics.evidence.sources.sead import (
    SEAD_GOVERNED_EVIDENCE_MANIFEST_SHA256,
    governed_sead_evidence_root,
    read_validated_sead_evidence_document,
)
from tests.support.repository import REPOSITORY_ROOT

pytestmark = pytest.mark.generated_artifacts

_REPOSITORY_ROOT = REPOSITORY_ROOT
_ACQUISITION_ROOT = (
    _REPOSITORY_ROOT / "data/sead/raw/acquisitions" / SEAD_GOVERNED_ACQUISITION_ID
)
_EVIDENCE_ROOT = governed_sead_evidence_root(_REPOSITORY_ROOT / "data")


def _reason_codes(value: object) -> tuple[str, ...] | list[str]:
    assert isinstance(value, (tuple, list))
    assert all(isinstance(item, str) for item in value)
    return value


def test_claim_writer_owns_creation_of_the_destination_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        claims_module,
        "build_sead_chronology_claim_bundle",
        lambda _: {"claim_count": 0},
    )
    destination = tmp_path / "candidate" / "data" / "sead" / "claims.json"

    written = write_sead_chronology_claim_bundle(tmp_path, destination)

    assert written == destination
    assert json.loads(destination.read_text(encoding="utf-8")) == {"claim_count": 0}


def test_admitted_sead_claims_reconcile_and_match_the_generated_bundle() -> None:
    bundle = build_sead_chronology_claim_bundle(_ACQUISITION_ROOT)
    authoritative = read_validated_sead_evidence_document(
        _EVIDENCE_ROOT,
        "chronology_claims.json",
        expected_run_id=SEAD_GOVERNED_ACQUISITION_ID,
        expected_manifest_sha256=SEAD_GOVERNED_EVIDENCE_MANIFEST_SHA256,
    )

    assert bundle["claim_count"] == 25_109
    assert bundle["country_counts"] == {
        "DK": 1_939,
        "FI": 59,
        "NO": 468,
        "SE": 22_643,
    }
    assert bundle["claim_type_counts"] == {
        "analysis_entity_age": 641,
        "dating_range": 7_377,
        "dendrochronology": 6_947,
        "geochronology": 87,
        "relative_period": 10_057,
    }
    assert bundle["comparability_counts"] == {
        "comparable": 13_170,
        "context_only": 11_238,
        "refused": 60,
        "unresolved": 641,
    }
    assert bundle["chronology_eligibility_counts"] == {
        "eligible": 13_170,
        "refused": 11_939,
    }
    assert bundle["propagation_status"] == "refused"
    assert bundle["propagation_reason_code"] == "source_classification_not_accepted"
    assert authoritative["propagation_status"] == "refused"
    assert (
        authoritative["propagation_reason_code"] == "source_classification_not_accepted"
    )
    assert authoritative["claim_count"] == bundle["claim_count"]
    source_claims = cast(list[dict[str, object]], bundle["claims"])
    authoritative_claims = cast(list[dict[str, object]], authoritative["claims"])
    assert [claim["chronology_claim_id"] for claim in authoritative_claims] == [
        claim["chronology_claim_id"] for claim in source_claims
    ]
    assert all(
        claim["propagation_eligibility"] == "refused"
        and isinstance(claim["observation_relation_id"], str)
        and claim["propagation_reason_codes"]
        in (
            ["source_classification_not_accepted"],
            ["source_native_observation_unavailable_at_analysis_entity"],
        )
        for claim in authoritative_claims
    )


def test_every_sead_claim_retains_subject_geography_and_raw_parent_identity() -> None:
    bundle = build_sead_chronology_claim_bundle(_ACQUISITION_ROOT)
    claims = cast(list[dict[str, object]], bundle["claims"])

    assert all(claim["country_code"] in {"SE", "DK", "NO", "FI"} for claim in claims)
    assert all(isinstance(claim["site_uuid"], str) for claim in claims)
    assert all(isinstance(claim["analysis_entity_id"], int) for claim in claims)
    assert all(isinstance(claim["source_payload_sha256"], str) for claim in claims)
    assert all(
        claim["selection_rule_version"] == "sead-retain-all-source-chronologies-v1"
        for claim in claims
    )
    eligible = [
        claim for claim in claims if claim["chronology_eligibility"] == "eligible"
    ]
    assert len(eligible) == 13_170
    assert all(isinstance(claim["younger_bp"], int) for claim in eligible)
    assert all(isinstance(claim["older_bp"], int) for claim in eligible)
    refused_negative = [
        claim
        for claim in claims
        if claim["comparability_status"] == "refused"
        and "negative_bp" in _reason_codes(claim["reason_codes"])
    ]
    assert len(refused_negative) == 60
    assert all(
        claim["chronology_eligibility"] == "refused" for claim in refused_negative
    )
    assert all(claim["younger_bp"] is None for claim in refused_negative)
    assert all(claim["older_bp"] is None for claim in refused_negative)


def test_bounded_chosen_age_claims_reconcile_each_retained_source_owner() -> None:
    """The source roster remains contextual until its selection lineage is qualified."""
    from collections import Counter
    import hashlib

    source_path = _ACQUISITION_ROOT / "payloads/tbl_analysis_entity_ages.json"
    raw = source_path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == (
        "532f8cc2c4e8c95f1943499bdc60b26c566dc1fe4f0647f75ba0c09ef14b685e"
    )
    source_rows = json.loads(raw)["rows"]
    by_id = {str(row["analysis_entity_age_id"]): row for row in source_rows}
    assert len(by_id) == len(source_rows) == 641
    assert Counter(row["dating_specifier"] for row in source_rows) == {
        "Chosen_Period": 537,
        "Chosen_C14": 70,
        "Chosen_Calendar": 34,
    }
    bundle = build_sead_chronology_claim_bundle(
        _ACQUISITION_ROOT, chronology_policy="bounded-v2"
    )
    claims = [
        claim
        for claim in bundle["claims"]
        if claim["claim_type"] == "analysis_entity_age"
    ]
    assert len(claims) == len(by_id)
    assert {claim["source_record_id"] for claim in claims} == set(by_id)
    for claim in claims:
        source = by_id[claim["source_record_id"]]
        projection = claim["source_age_value"]
        assert projection["analysis_entity_id"] == source["analysis_entity_id"]
        assert projection["dating_specifier"] == source["dating_specifier"]
        assert projection["chronology_id"] is source["chronology_id"] is None
        assert projection["source_age_values"] == {
            field: source[field]
            for field in ("age", "age_younger", "age_older", "age_range")
        }
        assert claim["chronology_eligibility"] == "refused"
        assert (claim["younger_bp"], claim["older_bp"]) == (None, None)
