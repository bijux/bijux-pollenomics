"""Chronology policy epochs cannot silently share the same bundle identity."""

import hashlib
import json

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
    with pytest.raises(ValueError, match="manifest does not match"):
        validate_bounded_chronology_product(manifest, claims)
