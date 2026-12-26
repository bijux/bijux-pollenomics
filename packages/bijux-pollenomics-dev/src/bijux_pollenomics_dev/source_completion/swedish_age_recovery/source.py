"""Bind a historical screen review to the retained Neotoma source authorities."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.analysis.lra.materialization.neotoma.accounting import (
    source_accounting,
)
from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
    assess_neotoma_pollen_screen,
)
from bijux_pollenomics.collection.sources.neotoma.production import (
    load_validated_neotoma_raw_archive,
)
from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    NeotomaEvidence,
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from .controls import describe_chronology_evidence, reconcile_native_controls
from .review import ChronologyRecoveryReview, review_chronology_gaps


@dataclass(frozen=True)
class CapturedRecoveryReview:
    """Source-qualified preliminary screen review and its exact input identities."""

    review: ChronologyRecoveryReview
    unit_evidence: tuple[dict[str, Any], ...]
    assigned_screen: tuple[dict[str, Any], ...]
    source_screen: tuple[dict[str, Any], ...]
    site_names: dict[str, str | None]
    age_claims: tuple[dict[str, Any], ...]
    chronology_evidence: tuple[dict[str, Any], ...]
    count_observations: tuple[dict[str, Any], ...]
    source_snapshot_id: str
    raw_manifest_sha256: str
    normalized_manifest_sha256: str
    screen_sha256: str
    owner_evidence_status: str
    unresolved_inventory_occurrences: int
    source_evidence: NeotomaEvidence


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


def _screen_decisions(document: dict[str, Any]) -> dict[str, tuple[Any, ...]]:
    rows = document.get("sample_decisions")
    if not isinstance(rows, list):
        raise ValueError("Screen lacks its sample decisions")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or any(
            field not in row for field in _DECISION_FIELDS
        ):
            raise ValueError("Screen decision is incomplete")
        key = row["sample_id"]
        if not isinstance(key, str) or not key or key in result:
            raise ValueError("Screen sample identity is missing or duplicated")
        result[key] = tuple(row[field] for field in _DECISION_FIELDS)
    return result


def capture_source_review(
    raw_root: Path, relational_root: Path, screen_path: Path, screen_sha256: str
) -> CapturedRecoveryReview:
    """Replay the screen and its raw-age binding before reviewing retained IDs.

    The existing native screen checks Swedish and unassigned source occurrence,
    age and model membership. Equality here is limited to screen decision fields:
    later audit metadata may legitimately add fields to the replay. The source
    epoch and owner status qualify custody, not original acquisition or rights.
    """
    if len(screen_sha256) != 64 or any(
        c not in "0123456789abcdef" for c in screen_sha256
    ):
        raise ValueError("Screen requires a lowercase SHA-256")
    screen_raw = read_regular_file(screen_path, max_bytes=128 * 1024 * 1024)
    if hashlib.sha256(screen_raw).hexdigest() != screen_sha256:
        raise ValueError("Retained screen differs from its expected identity")
    retained = json.loads(screen_raw)
    if not isinstance(retained, dict):
        raise ValueError("Screen must be an object")
    evidence = read_neotoma_evidence(raw_root, relational_root)
    manifest = evidence.manifest()
    normalized_sha = hashlib.sha256(evidence.manifest_bytes).hexdigest()
    raw_sha = dict(evidence.raw_files)["manifest.json"]
    if (
        retained.get("source_snapshot_id") != manifest["source_snapshot_id"]
        or retained.get("normalized_build_id") != manifest["build_id"]
        or retained.get("normalized_manifest_sha256") != normalized_sha
        or retained.get("raw_manifest_sha256") != raw_sha
    ):
        raise ValueError("Screen and source authority identities differ")
    replay = assess_neotoma_pollen_screen(evidence).as_dict()
    if _screen_decisions(retained) != _screen_decisions(replay):
        raise ValueError("Retained and source-replayed screen decisions differ")
    samples = [row.payload() for row in evidence.rows("samples")]
    assigned_screen = tuple(
        row for row in retained["sample_decisions"] if row["country_code"] == "SE"
    )
    site_ids = {row["site_id"] for row in assigned_screen}
    site_names: dict[str, str | None] = {}
    for source_site in evidence.rows("sites"):
        site = source_site.payload()
        site_id = site.get("site_id")
        if not isinstance(site_id, str) or not site_id:
            raise ValueError("Source site identity is invalid")
        if site_id not in site_ids:
            continue
        payload = site.get("source_payload")
        if (
            site_id in site_names
            or site.get("country_code") != "SE"
            or not isinstance(payload, dict)
        ):
            raise ValueError("Screen site owner or source payload is invalid")
        name = payload.get("sitename")
        if name is not None and not isinstance(name, str):
            raise ValueError("Screen site source name is invalid")
        site_names[site_id] = name
    if site_names.keys() != site_ids:
        raise ValueError("Screen site source roster differs")
    models = [row.payload() for row in evidence.rows("chronologies")]
    controls = [row.payload() for row in evidence.rows("chronology_controls")]
    conflicts = [row.payload() for row in evidence.rows("conflicts")]
    orphans = [row.payload() for row in evidence.rows("orphans")]
    age_claims = [row.payload() for row in evidence.rows("age_claims")]
    result = review_chronology_gaps(
        samples,
        retained["sample_decisions"],
        age_claims,
    )
    unit_evidence = describe_chronology_evidence(
        samples, models, controls, orphans, conflicts
    )
    raw_rows, source_snapshot = load_validated_neotoma_raw_archive(evidence.raw_root)
    if source_snapshot != manifest["source_snapshot_id"]:
        raise ValueError("Chronology source snapshot differs")
    reconcile_native_controls(
        raw_rows,
        models,
        controls,
        conflicts,
        {row["collection_unit_id"] for row in unit_evidence},
    )
    selected_units = {row["collection_unit_id"] for row in unit_evidence}
    selected_models = [
        row for row in models if row.get("collection_unit_id") in selected_units
    ]
    selected_model_ids = {row["chronology_id"] for row in selected_models}
    selected_controls = [
        row for row in controls if row.get("collection_unit_id") in selected_units
    ]
    selected_control_ids = {row["chronology_control_id"] for row in selected_controls}
    selected_orphans = [
        row
        for row in orphans
        if row.get("parent_id") in selected_units | selected_model_ids
    ]
    selected_conflicts = [
        row
        for row in conflicts
        if row.get("subject_id")
        in selected_units | selected_model_ids | selected_control_ids
    ]
    chronology_evidence = tuple(
        {"kind": kind, "source_record": row}
        for kind, records in (
            ("chronology", selected_models),
            ("control", selected_controls),
            ("orphan", selected_orphans),
            ("conflict", selected_conflicts),
        )
        for row in records
    )
    withheld = {row["sample_id"]: row for row in result.samples}
    accounting = source_accounting(evidence, sorted(withheld))
    observation_rows = []
    candidate_counts = dict.fromkeys(withheld, 0)
    observation_counts = dict.fromkeys(withheld, 0)
    for source_row in evidence.rows("observations"):
        sample_id = source_row.payload().get("sample_id")
        if sample_id not in withheld:
            continue
        record = accounting.observation(source_row)
        observation_rows.append(record)
        observation_counts[sample_id] += 1
        candidate_counts[sample_id] += int(record["count_status"] == "count_candidate")
    decisions_by_id = {d["sample_id"]: d for d in retained["sample_decisions"]}
    for sample_id, row in withheld.items():
        if candidate_counts[sample_id] != row["count_candidate_observations"]:
            raise ValueError("Retained source count support differs from screen")
        decision = decisions_by_id[sample_id]
        if observation_counts[sample_id] != decision["observation_count"]:
            raise ValueError("Retained observation count differs from screen")
    evidence.assert_unchanged()
    if read_regular_file(screen_path, max_bytes=128 * 1024 * 1024) != screen_raw:
        raise ValueError("Retained screen changed during source review")
    return CapturedRecoveryReview(
        result,
        unit_evidence,
        assigned_screen,
        tuple(retained["sample_decisions"]),
        site_names,
        tuple(row for row in age_claims if row.get("subject_id") in withheld),
        chronology_evidence,
        tuple(observation_rows),
        manifest["source_snapshot_id"],
        raw_sha,
        normalized_sha,
        screen_sha256,
        evidence.owner_evidence_status,
        evidence.unresolved_inventory_occurrences,
        evidence,
    )
