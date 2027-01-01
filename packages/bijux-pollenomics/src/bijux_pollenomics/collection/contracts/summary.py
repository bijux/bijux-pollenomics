from __future__ import annotations

from collections.abc import Mapping
import json
from pathlib import Path
import re
from typing import cast, get_type_hints

from .cardinality import require_nonnegative_count
from .models import (
    LEGACY_SOURCE_INVENTORY_ENCODING,
    SOURCE_INVENTORY_ENCODING,
    DataCollectionSummary,
)

__all__ = [
    "validate_collection_summary_file",
    "validate_collection_summary_payload",
]

_REQUIRED_TOP_LEVEL_KEYS = (
    "generated_on",
    "output_root",
    "version",
    "collected_sources",
    "source_output_roots",
    "source_metadata",
    "source_hashes",
    "source_provenance",
    "source_replacement_rules",
    "source_traceability",
    "contract_artifacts",
    "source_family_state_rows",
    "summary_path",
)
_SUMMARY_COUNT_FIELDS = tuple(
    name
    for name, annotation in get_type_hints(DataCollectionSummary).items()
    if name.endswith("_count") and annotation is int
)


def validate_collection_summary_payload(payload: Mapping[str, object]) -> None:
    """Validate one collection-summary payload independent of collection runtime."""
    for key in _REQUIRED_TOP_LEVEL_KEYS:
        if key not in payload:
            raise ValueError(f"collection summary missing required field: {key}")

    _validate_collection_summary_counts(payload)
    for key in ("generated_on", "output_root", "version", "summary_path"):
        _require_text(payload, key, "collection summary")

    collected_sources = payload["collected_sources"]
    if not isinstance(collected_sources, list):
        raise ValueError("collection summary field `collected_sources` must be a list")
    if any(
        not isinstance(source, str) or not source.strip()
        for source in collected_sources
    ):
        raise ValueError("collection summary contains invalid source key")
    if len(set(collected_sources)) != len(collected_sources):
        raise ValueError("collection summary contains duplicate source keys")

    _validate_mapping(payload, "source_output_roots")
    _validate_mapping(payload, "source_metadata")
    _validate_mapping(payload, "source_hashes")
    _validate_mapping(payload, "source_provenance")
    _validate_mapping(payload, "source_replacement_rules")
    _validate_mapping(payload, "source_traceability")
    _validate_mapping(payload, "contract_artifacts")

    source_family_state_rows = payload["source_family_state_rows"]
    if not isinstance(source_family_state_rows, list):
        raise ValueError(
            "collection summary field `source_family_state_rows` must be a list"
        )
    source_family_keys: set[str] = set()
    for row in source_family_state_rows:
        if not isinstance(row, Mapping):
            raise ValueError(
                "collection summary contains invalid source-family state row"
            )
        for key in (
            "source_key",
            "raw_status",
            "normalized_status",
            "reviewed_status",
            "published_status",
            "authority_status",
            "authority_reasons",
            "coverage_metrics",
        ):
            if key not in row:
                raise ValueError(
                    f"collection summary source-family state row missing field: {key}"
                )
        source_key = row["source_key"]
        if (
            not isinstance(source_key, str)
            or not source_key.strip()
            or source_key in source_family_keys
        ):
            raise ValueError(
                "collection summary source-family owner must be nonempty and unique"
            )
        source_family_keys.add(source_key)
        for field in (
            "raw_status",
            "normalized_status",
            "reviewed_status",
            "published_status",
        ):
            status = row[field]
            if not isinstance(status, str) or status not in {
                "present",
                "missing",
                "invalid",
                "optional_absent",
                "refused",
            }:
                raise ValueError(
                    f"collection summary source-family state has invalid {field}"
                )
        if row["authority_status"] not in {
            "admitted",
            "not_required",
            "refused",
            "review_required",
        }:
            raise ValueError(
                "collection summary source-family state row has invalid authority status"
            )
        authority_reasons = row["authority_reasons"]
        if not isinstance(authority_reasons, list) or any(
            not isinstance(reason, str) or not reason for reason in authority_reasons
        ):
            raise ValueError(
                "collection summary source-family state row has invalid authority reasons"
            )
        coverage_metrics = row["coverage_metrics"]
        if not isinstance(coverage_metrics, Mapping) or any(
            not isinstance(key, str)
            or not key.strip()
            or (
                value is not None
                and (isinstance(value, bool) or not isinstance(value, int) or value < 0)
            )
            for key, value in coverage_metrics.items()
        ):
            raise ValueError(
                "collection summary source-family state row has invalid coverage metrics"
            )

    source_output_roots = cast(Mapping[str, object], payload["source_output_roots"])
    source_metadata = cast(Mapping[str, object], payload["source_metadata"])
    source_hashes = cast(Mapping[str, object], payload["source_hashes"])
    source_provenance = cast(Mapping[str, object], payload["source_provenance"])
    source_replacement_rules = cast(
        Mapping[str, object], payload["source_replacement_rules"]
    )
    source_traceability = cast(Mapping[str, object], payload["source_traceability"])
    contract_artifacts = cast(Mapping[str, object], payload["contract_artifacts"])

    for source in collected_sources:
        if source not in source_output_roots:
            raise ValueError(
                f"collection summary missing output root for source: {source}"
            )
        if source not in source_metadata:
            raise ValueError(
                f"collection summary missing metadata for source: {source}"
            )
        if source not in source_hashes:
            raise ValueError(f"collection summary missing hashes for source: {source}")
        if source not in source_provenance:
            raise ValueError(
                f"collection summary missing provenance record for source: {source}"
            )
        if source not in source_replacement_rules:
            raise ValueError(
                f"collection summary missing replacement rules for source: {source}"
            )
        if source not in source_traceability:
            raise ValueError(
                f"collection summary missing traceability record for source: {source}"
            )

        output_root = _require_text(
            source_output_roots, source, "collection source output root"
        )
        _validate_source_identity(
            source,
            output_root,
            source_metadata[source],
            source_hashes[source],
            source_provenance[source],
            source_replacement_rules[source],
            source_traceability[source],
        )

    for artifact_key in (
        "source_family_contracts",
        "source_family_evidence_stage_matrix",
        "source_spatiotemporal_posture_registry",
        "source_fact_ownership_registry",
        "evidence_artifact_contracts",
    ):
        if artifact_key not in contract_artifacts:
            raise ValueError(
                f"collection summary missing contract artifact path: {artifact_key}"
            )

    for key in contract_artifacts:
        _require_text(
            contract_artifacts, key, "collection summary contract artifact path"
        )


def _require_text(row: Mapping[str, object], key: str, label: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} requires nonempty text for {key}")
    return value


def _source_row(source: str, field: str, value: object) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError(
            f"collection summary {field} is malformed for source: {source}"
        )
    if "source" in value and value["source"] != source:
        raise ValueError(
            f"collection summary {field} carries a different source identity: {source}"
        )
    return value


def _validate_source_identity(
    source: str,
    output_root: str,
    metadata_value: object,
    hashes_value: object,
    provenance_value: object,
    replacement_value: object,
    traceability_value: object,
) -> None:
    metadata = _source_row(source, "metadata", metadata_value)
    hashes = _source_row(source, "hashes", hashes_value)
    provenance = _source_row(source, "provenance", provenance_value)
    replacement = _source_row(source, "replacement rules", replacement_value)
    traceability = _source_row(source, "traceability", traceability_value)
    encoding = hashes.get("inventory_encoding", LEGACY_SOURCE_INVENTORY_ENCODING)
    if encoding == LEGACY_SOURCE_INVENTORY_ENCODING:
        # The legacy hash receipt had no independently declared source owner.
        if "source" in hashes:
            raise ValueError(
                f"collection summary legacy hash receipt contains versioned owner: {source}"
            )
        declared_versions = [
            row[key]
            for row, key in (
                (metadata, "version"),
                (provenance, "version"),
                (traceability, "source_version"),
            )
            if key in row
        ]
        if (
            any(
                not isinstance(version, str) or not version.strip()
                for version in declared_versions
            )
            or len(set(declared_versions)) > 1
        ):
            raise ValueError(
                f"collection summary legacy source versions disagree: {source}"
            )
        optional_identity_claims = (
            (provenance, "snapshot_root", output_root),
            (provenance, "normalized_root", str(Path(output_root) / "normalized")),
            (replacement, "final_output_root", output_root),
            (traceability, "source_identity", source),
        )
        if any(
            key in row and row[key] != expected
            for row, key, expected in optional_identity_claims
        ):
            raise ValueError(
                f"collection summary legacy source identity or paths disagree: {source}"
            )
        if not _is_sha256(hashes.get("snapshot_sha256")):
            raise ValueError(
                f"collection summary missing or invalid snapshot_sha256: {source}"
            )
        if any(
            row.get("inventory_encoding", encoding) != encoding
            for row in (provenance, traceability)
        ):
            raise ValueError(
                f"collection summary mixes inventory encodings for source: {source}"
            )
        for key in ("snapshot_sha256", "normalized_sha256"):
            if key not in hashes and any(
                key in row for row in (provenance, traceability)
            ):
                raise ValueError(
                    f"collection summary missing hash authority for {key}: {source}"
                )
            claimed = tuple(
                row[key] for row in (hashes, provenance, traceability) if key in row
            )
            if claimed and (
                not _is_sha256(claimed[0])
                or any(value != claimed[0] for value in claimed[1:])
            ):
                raise ValueError(
                    f"collection summary {key} disagrees for source: {source}"
                )
        return
    if encoding != SOURCE_INVENTORY_ENCODING or any(
        row.get("source") != source
        for row in (metadata, hashes, provenance, replacement, traceability)
    ):
        raise ValueError(
            f"collection summary has mismatched versioned inventory identity: {source}"
        )
    for field in ("license", "retrieved_on", "acquisition_method"):
        _require_text(metadata, field, f"collection metadata for {source}")
    for field in ("display_name", "evidence_family"):
        _require_text(provenance, field, f"collection provenance for {source}")
    _require_text(
        traceability, "dispute_token", f"collection traceability for {source}"
    )
    mode = replacement.get("refresh_mode")
    stage_root = replacement.get("staging_output_root")
    if (
        provenance.get("snapshot_root") != output_root
        or provenance.get("normalized_root") != str(Path(output_root) / "normalized")
        or replacement.get("final_output_root") != output_root
        or "staging_output_root" not in replacement
        or type(replacement.get("destructive_refresh")) is not bool
        or type(replacement.get("preserves_previous_on_failure")) is not bool
        or (mode == "owned_callback_replacement" and stage_root is not None)
        or (
            mode == "staging_swap"
            and (not isinstance(stage_root, str) or not stage_root.strip())
        )
        or mode not in ("owned_callback_replacement", "staging_swap")
    ):
        raise ValueError(
            f"collection summary provenance or replacement paths disagree for source: {source}"
        )
    version = metadata.get("version")
    if (
        not isinstance(version, str)
        or not version.strip()
        or provenance.get("version") != version
        or traceability.get("source_version") != version
        or traceability.get("source_identity") != source
        or any(
            row.get("inventory_encoding") != encoding
            for row in (provenance, traceability)
        )
        or any(
            provenance.get(key) != metadata.get(key)
            for key in ("license", "retrieved_on", "acquisition_method")
        )
    ):
        raise ValueError(
            f"collection summary metadata and provenance disagree for source: {source}"
        )
    for key in ("snapshot_sha256", "normalized_sha256"):
        digest = hashes.get(key)
        if (
            not _is_sha256(digest)
            or provenance.get(key) != digest
            or traceability.get(key) != digest
        ):
            raise ValueError(f"collection summary {key} disagrees for source: {source}")


def _is_sha256(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _validate_collection_summary_counts(payload: Mapping[str, object]) -> None:
    for key in _SUMMARY_COUNT_FIELDS:
        if key not in payload:
            raise ValueError(f"collection summary missing required field: {key}")
        require_nonnegative_count(payload[key], field=f"collection summary {key}")


def _unique_json_members(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject ambiguous members before interpreting nested source evidence."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(
                f"collection summary contains duplicate JSON member: {key}"
            )
        result[key] = value
    return result


def validate_collection_summary_file(summary_path: Path) -> dict[str, object]:
    """Load and validate one collection-summary file."""
    payload = json.loads(
        Path(summary_path).read_text(encoding="utf-8"),
        object_pairs_hook=_unique_json_members,
    )
    if not isinstance(payload, dict):
        raise ValueError("collection summary payload must be a JSON object")
    validate_collection_summary_payload(payload)
    return dict(payload)


def _validate_mapping(payload: Mapping[str, object], key: str) -> None:
    value = payload[key]
    if not isinstance(value, Mapping):
        raise ValueError(f"collection summary field `{key}` must be a JSON object")
