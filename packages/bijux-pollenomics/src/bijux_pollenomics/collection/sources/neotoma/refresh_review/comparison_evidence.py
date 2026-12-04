"""Bounded prospective evidence for an existing Neotoma refresh review."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re
from typing import cast

from bijux_pollenomics.evidence.sources.neotoma import (
    validate_neotoma_relational_materialization,
)

from ..production import (
    NeotomaProductionConfig,
    _build_id,
    _load_validated_boundary_authority,
    load_validated_neotoma_raw_archive,
)
from .operations_api import build_neotoma_refresh_review


def selection_change_counts(
    prior: Mapping[str, object], candidate: Mapping[str, object]
) -> dict[str, int]:
    """Count identity-aligned source-reference changes without exporting rows."""
    for identity, value in (*prior.items(), *candidate.items()):
        if not isinstance(identity, str) or not identity:
            raise ValueError("chronology identity must be nonempty text")
        if value is not None and type(value) is not bool:
            raise ValueError("chronology selection must be boolean or null")
    common = prior.keys() & candidate.keys()
    result = {
        "matched": len(common),
        "false_to_true": 0,
        "true_to_false": 0,
        "unknown_to_known": 0,
        "known_to_unknown": 0,
        "unchanged_known": 0,
        "unchanged_unknown": 0,
        "prior_only": len(prior.keys() - candidate.keys()),
        "candidate_only": len(candidate.keys() - prior.keys()),
    }
    for identity in common:
        old, new = prior[identity], candidate[identity]
        if old is None and new is None:
            result["unchanged_unknown"] += 1
        elif old is None:
            result["unknown_to_known"] += 1
        elif new is None:
            result["known_to_unknown"] += 1
        elif old == new:
            result["unchanged_known"] += 1
        elif old is False:
            result["false_to_true"] += 1
        else:
            result["true_to_false"] += 1
    return result


def _selections(root: Path, manifest: Mapping[str, object]) -> dict[str, object]:
    surfaces = cast(dict[str, object], manifest["surfaces"])
    surface = cast(dict[str, object], surfaces["chronologies"])
    records: dict[str, object] = {}
    for raw in cast(list[dict[str, object]], surface["parts"]):
        path = root / str(raw["path"])
        if path.is_symlink() or not path.is_file():
            raise ValueError("chronology part is not a regular file")
        body = path.read_bytes()
        if hashlib.sha256(body).hexdigest() != raw["sha256"]:
            raise ValueError("chronology part changed during comparison")
        payload = json.loads(body)
        for row in payload["rows"]:
            identity = row["chronology_id"]
            if not isinstance(identity, str) or not identity or identity in records:
                raise ValueError("duplicate or invalid chronology identity")
            if "selected_by_collection_unit_reference" not in row:
                raise ValueError("missing chronology selection")
            records[identity] = row["selected_by_collection_unit_reference"]
    return records


def build_neotoma_refresh_comparison_evidence(
    *,
    prior_baseline: Mapping[str, object],
    candidate_baseline: Mapping[str, object],
    prior_relational_root: Path,
    candidate_relational_root: Path,
    raw_archive_root: Path,
    candidate_boundary_root: Path,
    requested_config: NeotomaProductionConfig,
    asserted_producer_revision: str,
    asserted_command: str,
    asserted_source_sha256: Mapping[str, str],
) -> dict[str, object]:
    """Compare validated on-disk inputs; execution and provenance are not attested."""
    if not asserted_producer_revision.strip() or not asserted_command.strip():
        raise ValueError("producer revision and command assertions must be nonempty")
    if not asserted_source_sha256 or any(
        not isinstance(path, str)
        or not path.strip()
        or not isinstance(digest, str)
        or re.fullmatch(r"[0-9a-f]{64}", digest) is None
        for path, digest in asserted_source_sha256.items()
    ):
        raise ValueError("asserted source identities must contain SHA-256 values")
    review = build_neotoma_refresh_review(prior_baseline, candidate_baseline)
    prior_manifest = validate_neotoma_relational_materialization(prior_relational_root)
    candidate_manifest = validate_neotoma_relational_materialization(
        candidate_relational_root
    )
    for baseline, manifest in (
        (prior_baseline, prior_manifest),
        (candidate_baseline, candidate_manifest),
    ):
        identity = cast(Mapping[str, object], baseline["identity"])
        for key in (
            "source_snapshot_id",
            "build_id",
            "relational_materialization_sha256",
        ):
            manifest_key = (
                "materialization_sha256"
                if key == "relational_materialization_sha256"
                else key
            )
            if identity.get(key) != manifest.get(manifest_key):
                raise ValueError("baseline and relational materialization differ")
    snapshot = prior_manifest["source_snapshot_id"]
    if snapshot != candidate_manifest["source_snapshot_id"]:
        raise ValueError("comparison requires the same source snapshot")
    _, raw_snapshot = load_validated_neotoma_raw_archive(raw_archive_root)
    if snapshot != raw_snapshot:
        raise ValueError("raw archive and materialization source snapshot differ")
    boundary = _load_validated_boundary_authority(candidate_boundary_root)
    config = requested_config.validated()
    expected = _build_id(
        source_snapshot_id=snapshot,
        boundary_authority_id=boundary.authority_id,
        config=config,
    )
    if expected != candidate_manifest["build_id"]:
        raise ValueError("declared config and boundary do not match candidate build")
    counts = selection_change_counts(
        _selections(prior_relational_root, prior_manifest),
        _selections(candidate_relational_root, candidate_manifest),
    )
    return {
        "schema_version": "neotoma-refresh-comparison-evidence.v1",
        "review": review,
        "source_snapshot_id": snapshot,
        "declared_candidate_boundary_authority_id": boundary.authority_id,
        "requested_config": asdict(config),
        "candidate_build_id_recomputed": expected,
        "chronology_selection_changes": counts,
        "caller_assertions": {
            "producer_revision": asserted_producer_revision,
            "command": asserted_command,
            "source_sha256": dict(sorted(asserted_source_sha256.items())),
        },
        "asserted_source_hashes_verified": False,
        "execution_attested": False,
        "loaded_code_attested": False,
        "actual_execution_inputs_attested": False,
        "atomic_input_snapshot_attested": False,
        "source_rights_or_scientific_admission_asserted": False,
        "scope": "On-disk consistency and selection comparison; the declared config and boundary are not attested execution inputs. Coherent replacement of inputs can change this result.",
    }
