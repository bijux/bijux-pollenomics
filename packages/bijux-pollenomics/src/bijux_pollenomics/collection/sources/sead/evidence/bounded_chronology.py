"""Build a separately identified, non-published bounded chronology product."""

from __future__ import annotations

import hashlib
import json

from bijux_pollenomics.collection.sources.sead.acquisition.admission import (
    SeadMaterializedAdmissionSnapshot,
)

from .claims import build_sead_chronology_claim_bundle_from_snapshot


def build_bounded_chronology_product(
    snapshot: SeadMaterializedAdmissionSnapshot,
) -> tuple[dict[str, object], dict[str, object]]:
    """Build an in-memory product; persistence requires an execution receipt."""
    claims = build_sead_chronology_claim_bundle_from_snapshot(
        snapshot, chronology_policy="bounded-v2"
    )
    return _manifest(claims), claims


def validate_bounded_chronology_product(
    manifest: dict[str, object], claims: dict[str, object]
) -> None:
    """Check manifest correspondence without asserting producer authenticity."""
    if manifest != _manifest(claims):
        raise ValueError("SEAD bounded chronology manifest does not match claims")


def _manifest(claims: dict[str, object]) -> dict[str, object]:
    if (
        claims.get("schema_version") != "sead-chronology-claim-bundle.v2"
        or claims.get("chronology_policy") != "bounded-v2"
    ):
        raise ValueError("SEAD bounded chronology policy or schema is unsupported")
    manifest: dict[str, object] = {
        "schema_version": "sead-bounded-chronology-manifest.v1",
        "chronology_policy": "bounded-v2",
        "claim_bundle_schema": claims["schema_version"],
        "claim_count": claims["claim_count"],
        "claim_bundle_sha256": _digest(claims),
        "acquisition_manifest_sha256": claims["acquisition_manifest_sha256"],
        "acquisition_bundle_sha256": claims["acquisition_bundle_sha256"],
        "table_payload_sha256": claims["table_payload_sha256"],
        "producer_code_identity": "external_execution_receipt_required",
    }
    return manifest


def _digest(document: dict[str, object]) -> str:
    return hashlib.sha256(
        json.dumps(
            document,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()
