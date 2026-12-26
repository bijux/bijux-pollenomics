"""Reproduce signed-age review from the retained Neotoma evidence boundary."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any

from bijux_pollenomics.analysis.lra.materialization.models import canonical_bytes
from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
    assess_neotoma_pollen_screen,
)
from bijux_pollenomics.analysis.lra.materialization.reading import read_neotoma_evidence
from bijux_pollenomics.core.filesystem import read_regular_file

from .collection_dates import collection_year_relation
from .review import review_signed_claims
from .windows import recent_window

_DECISION_FIELDS = (
    "sample_id",
    "country_code",
    "site_id",
    "collection_unit_id",
    "dataset_id",
    "observation_count",
    "count_candidate_observations",
    "pollen_count_observations",
    "owned_comparable_age_claim_ids",
    "screen_status",
    "reason_codes",
    "lra_admission_status",
)


def _decisions(value: object) -> dict[str, bytes]:
    if not isinstance(value, list):
        raise ValueError("Source screen decision population is unavailable")
    result = {}
    for row in value:
        if not isinstance(row, dict) or any(
            field not in row for field in _DECISION_FIELDS
        ):
            raise ValueError("Source screen decision is incomplete")
        identity = row["sample_id"]
        if not isinstance(identity, str) or not identity or identity in result:
            raise ValueError("Source screen sample identity is invalid or duplicated")
        result[identity] = canonical_bytes(
            {field: row[field] for field in _DECISION_FIELDS}
        )
    return result


def capture(
    raw_root: Path, relational_root: Path, screen_path: Path, screen_sha256: str
) -> dict[str, Any]:
    """Verify the retained screen and source; return a private, unadmitted account.

    Verified source bytes do not authenticate original acquisition or grant
    permission to redistribute chronology information or derivative products.
    """
    if re.fullmatch(r"[0-9a-f]{64}", screen_sha256) is None:
        raise ValueError("An exact screen digest is required")
    screen_bytes = read_regular_file(screen_path, max_bytes=128 * 1024 * 1024)
    if hashlib.sha256(screen_bytes).hexdigest() != screen_sha256:
        raise ValueError("Retained screen digest differs")
    screen = json.loads(screen_bytes)
    if not isinstance(screen, dict):
        raise ValueError("Retained screen must be an object")
    evidence = read_neotoma_evidence(raw_root, relational_root)
    manifest = evidence.manifest()
    if (
        screen.get("source_snapshot_id") != manifest.get("source_snapshot_id")
        or screen.get("normalized_build_id") != manifest.get("build_id")
        or screen.get("raw_manifest_sha256")
        != dict(evidence.raw_files).get("manifest.json")
        or screen.get("normalized_manifest_sha256")
        != hashlib.sha256(evidence.manifest_bytes).hexdigest()
    ):
        raise ValueError("Screen and source identities differ")
    replay = assess_neotoma_pollen_screen(evidence).as_dict()
    if _decisions(screen.get("sample_decisions")) != _decisions(
        replay.get("sample_decisions")
    ):
        raise ValueError("Retained and source-replayed decisions differ")
    samples = [row.payload() for row in evidence.rows("samples")]
    claims = [row.payload() for row in evidence.rows("age_claims")]
    units = [row.payload() for row in evidence.rows("collection_units")]
    by_unit = {row["collection_unit_id"]: row for row in units}
    if len(by_unit) != len(units):
        raise ValueError("Source collection unit identities are duplicated")
    by_claim = {row["chronology_claim_id"]: row for row in claims}
    if len(by_claim) != len(claims):
        raise ValueError("Source chronology claim identities are duplicated")
    review = review_signed_claims(samples, screen["sample_decisions"], claims)
    for sample in review["samples"]:
        unit = by_unit.get(sample["collection_unit_id"])
        if not isinstance(unit, dict) or any(
            unit.get(field) != sample[field] for field in ("site_id", "country_code")
        ):
            raise ValueError("Collection date owner differs from the source sample")
        payload = unit.get("source_payload")
        if not isinstance(payload, dict):
            raise ValueError("Collection unit native payload is unavailable")
        for source in sample["claims"]:
            claim = by_claim[source["claim_id"]]
            source["point_window"] = recent_window(claim)
            source["collection_year_relation"] = collection_year_relation(
                claim["source_age_value"], payload.get("colldate")
            )
    evidence.assert_unchanged()
    if read_regular_file(screen_path, max_bytes=128 * 1024 * 1024) != screen_bytes:
        raise ValueError("Retained screen changed during capture")
    return {
        "schema_version": "swedish-recent-source-claims.v1",
        "source_snapshot_id": manifest["source_snapshot_id"],
        "raw_manifest_sha256": screen["raw_manifest_sha256"],
        "normalized_manifest_sha256": screen["normalized_manifest_sha256"],
        "screen_sha256": screen_sha256,
        "owner_evidence_status": evidence.owner_evidence_status,
        "rights": "unresolved_for_age_model_and_derivative_use",
        "source_scope": "assigned Swedish screen; unassigned register sites not evaluated",
        "review": review,
    }
