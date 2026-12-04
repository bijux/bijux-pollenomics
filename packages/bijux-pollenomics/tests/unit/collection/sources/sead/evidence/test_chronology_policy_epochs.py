"""Chronology policy epochs cannot silently share the same bundle identity."""

from collections import Counter
from copy import deepcopy
import hashlib
import json
from typing import cast

import pytest

from bijux_pollenomics.collection.sources.sead.evidence.bounded_chronology import (
    build_bounded_chronology_product,
    validate_bounded_chronology_product,
)
from bijux_pollenomics.collection.sources.sead.evidence.claims import (
    build_sead_chronology_claim_bundle_from_snapshot,
)
from bijux_pollenomics.reporting.map_document.evidence_projection.sead.admission import (
    validate_evidence_headers,
)
from tests.unit.collection.sources.sead.evidence.test_native_rows import (
    _claims,
    _snapshot,
    _tables,
)


def test_qualified_source_has_distinct_policy_epochs() -> None:
    tables = _tables()
    tables["tbl_analysis_dating_ranges"][0].update(
        low_value=1558, high_value=None, low_qualifier="from"
    )
    snapshot = _snapshot(tables)
    old = build_sead_chronology_claim_bundle_from_snapshot(snapshot)
    new = build_sead_chronology_claim_bundle_from_snapshot(
        snapshot, chronology_policy="bounded-v2"
    )
    old_claim = next(row for row in _claims(old) if row["claim_type"] == "dating_range")
    new_claim = next(row for row in _claims(new) if row["claim_type"] == "dating_range")
    assert old["schema_version"] == "sead-chronology-claim-bundle.v1"
    assert new["schema_version"] == "sead-chronology-claim-bundle.v2"
    assert new["chronology_policy"] == "bounded-v2"
    assert old_claim["chronology_eligibility"] == "eligible"
    assert new_claim["chronology_eligibility"] == "refused"
    assert "qualified_one_sided_interval" in new_claim["reason_codes"]
    with pytest.raises(ValueError, match="schema is unsupported"):
        validate_evidence_headers(new, {}, {}, {})


def test_unknown_policy_is_refused() -> None:
    with pytest.raises(ValueError, match="policy"):
        build_sead_chronology_claim_bundle_from_snapshot(
            _snapshot(_tables()), chronology_policy="unknown"
        )


def test_bounded_manifest_binds_product_and_source_and_requires_code_receipt() -> None:
    snapshot = _snapshot(_tables())
    manifest, claims = build_bounded_chronology_product(snapshot)
    body = json.dumps(
        claims,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    assert manifest["claim_bundle_sha256"] == hashlib.sha256(body).hexdigest()
    assert (
        manifest["acquisition_manifest_sha256"]
        == snapshot.admission["acquisition_manifest_sha256"]
    )
    assert manifest["table_payload_sha256"] == claims["table_payload_sha256"]
    assert manifest["chronology_policy"] == "bounded-v2"
    assert manifest["producer_code_identity"] == "external_execution_receipt_required"
    validate_bounded_chronology_product(manifest, claims)
    claims["claim_count"] = 0
    with pytest.raises(ValueError):
        validate_bounded_chronology_product(manifest, claims)


@pytest.mark.parametrize(
    "corruption",
    [
        "missing",
        "count",
        "duplicate",
        "schema",
        "summary",
        "boolean_count",
        "reason",
        "eligibility",
        "malformed_row",
    ],
)
def test_rehashed_inconsistent_claims_are_refused(corruption: str) -> None:
    manifest, bundle = build_bounded_chronology_product(_snapshot(_tables()))
    bundle = deepcopy(bundle)
    rows = cast(list[dict[str, object]], bundle["claims"])
    if corruption == "missing":
        del bundle["claims"]
    elif corruption == "count":
        bundle["claim_count"] = 0
    elif corruption == "duplicate":
        rows[1]["chronology_claim_id"] = rows[0]["chronology_claim_id"]
    elif corruption == "schema":
        rows[0]["schema_version"] = "sead-chronology-claim.v1"
    elif corruption == "summary":
        bundle["country_counts"] = {"SE": 999}
    elif corruption == "boolean_count":
        counts = cast(dict[str, object], bundle["claim_type_counts"])
        counts["dating_range"] = True
    elif corruption == "reason":
        bundle["refusal_reason_counts"] = {"invented": 1}
    elif corruption == "malformed_row":
        rows[0]["comparability_status"] = []
    else:
        rows[0]["chronology_eligibility"] = "unknown"
    manifest = deepcopy(manifest)
    manifest["claim_count"] = bundle["claim_count"]
    manifest["claim_bundle_sha256"] = hashlib.sha256(
        json.dumps(
            bundle,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()
    with pytest.raises(ValueError):
        validate_bounded_chronology_product(manifest, bundle)


@pytest.mark.parametrize(
    "corruption",
    [
        "interval",
        "eligibility",
        "propagation",
        "claim_id",
        "subject_id",
        "subject_type",
        "relation_path",
    ],
)
def test_rehashed_semantic_disagreement_is_refused(corruption: str) -> None:
    manifest, bundle = build_bounded_chronology_product(_snapshot(_tables()))
    rows = cast(list[dict[str, object]], bundle["claims"])
    row = next(item for item in rows if item["chronology_eligibility"] == "eligible")
    if corruption == "interval":
        row.update(younger_bp=1, older_bp=2)
    elif corruption == "eligibility":
        row["chronology_eligibility"] = "refused"
        bundle["chronology_eligibility_counts"] = dict(
            Counter(item["chronology_eligibility"] for item in rows)
        )
    elif corruption == "propagation":
        row["propagation_eligibility"] = "eligible"
        row["propagation_reason_codes"] = []
    elif corruption == "claim_id":
        row["chronology_claim_id"] = "sead:forged:claim:999"
    elif corruption == "subject_id":
        row["subject_id"] = "999999"
    elif corruption == "subject_type":
        row["subject_type"] = "forged"
    else:
        row["source_relation_path"] = []
    manifest["claim_bundle_sha256"] = hashlib.sha256(
        json.dumps(
            bundle,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()
    with pytest.raises(ValueError):
        validate_bounded_chronology_product(manifest, bundle)


@pytest.mark.parametrize("index", [0, 1])
def test_missing_native_identity_requires_original_source_order(index: int) -> None:
    manifest, bundle = build_bounded_chronology_product(_snapshot(_tables()))
    rows = cast(list[dict[str, object]], bundle["claims"])
    row = next(item for item in rows if item["claim_type"] == "dating_range")
    source = cast(dict[str, object], row["source_age_value"])
    source["analysis_dating_range_id"] = None
    row["source_record_id"] = f"missing-{index}"
    row["chronology_claim_id"] = f"sead:{row['site_uuid']}:dating_range:missing-{index}"
    manifest["claim_bundle_sha256"] = hashlib.sha256(
        json.dumps(
            bundle,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()
    with pytest.raises(ValueError, match="cannot verify source-row order"):
        validate_bounded_chronology_product(manifest, bundle)
