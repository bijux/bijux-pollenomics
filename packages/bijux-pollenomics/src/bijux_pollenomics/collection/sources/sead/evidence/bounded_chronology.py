"""Build a separately identified, non-published bounded chronology product."""

from __future__ import annotations

from collections import Counter
import hashlib
import json

from bijux_pollenomics.collection.sources.sead.acquisition.admission import (
    SeadMaterializedAdmissionSnapshot,
)
from bijux_pollenomics.core.text import clean_optional_text

from .claims import build_sead_chronology_claim_bundle_from_snapshot
from .native_chronology_projection import validate_native_chronology_projection
from .normalization.chronology_claims import (
    CHRONOLOGY_CLAIM_SPECS,
    normalize_sead_chronology_claims,
    sead_claim_subject,
    sead_source_relation_path,
)


def build_bounded_chronology_product(
    snapshot: SeadMaterializedAdmissionSnapshot,
) -> tuple[dict[str, object], dict[str, object]]:
    """Build an in-memory product; persistence requires an execution receipt."""
    claims = build_sead_chronology_claim_bundle_from_snapshot(
        snapshot, chronology_policy="bounded-v2", historical_calendar_replay=True
    )
    return _manifest(claims), claims


def read_bounded_chronology_product(
    payload: bytes,
) -> tuple[dict[str, object], dict[str, object]]:
    """Read and validate a retained bounded-v2 product after caller identity checks."""
    claims = json.loads(payload)
    if not isinstance(claims, dict):
        raise ValueError("SEAD bounded chronology product must be an object")
    return _manifest(claims), claims


def validate_bounded_chronology_product(
    manifest: dict[str, object], claims: dict[str, object]
) -> None:
    """Check manifest correspondence without asserting producer authenticity."""
    if manifest != _manifest(claims):
        raise ValueError("SEAD bounded chronology manifest does not match claims")


def build_source_limit_chronology_product(
    snapshot: SeadMaterializedAdmissionSnapshot,
) -> tuple[dict[str, object], dict[str, object]]:
    """Build the explicit source-limit epoch without promoting public output."""
    claims = build_sead_chronology_claim_bundle_from_snapshot(
        snapshot, chronology_policy="source-limits-v3", historical_calendar_replay=True
    )
    return _manifest(claims, source_limits=True), claims


def validate_source_limit_chronology_product(
    manifest: dict[str, object], claims: dict[str, object]
) -> None:
    """Check the source-limit epoch without claiming producer authentication."""
    if manifest != _manifest(claims, source_limits=True):
        raise ValueError("SEAD source-limit chronology manifest does not match claims")


def build_native_orientation_chronology_product(
    snapshot: SeadMaterializedAdmissionSnapshot,
) -> tuple[dict[str, object], dict[str, object]]:
    """Build a separately versioned native-endpoint orientation epoch."""
    claims = build_sead_chronology_claim_bundle_from_snapshot(
        snapshot,
        chronology_policy="native-orientation-v4",
        historical_calendar_replay=True,
    )
    return _manifest(claims, source_limits=True, native_orientation=True), claims


def validate_native_orientation_chronology_product(
    manifest: dict[str, object], claims: dict[str, object]
) -> None:
    """Recompute v4 source correspondence without authenticating acquisition."""
    if manifest != _manifest(claims, source_limits=True, native_orientation=True):
        raise ValueError(
            "SEAD native-orientation chronology manifest does not match claims"
        )


def build_source_calendar_chronology_product(
    snapshot: SeadMaterializedAdmissionSnapshot,
) -> tuple[dict[str, object], dict[str, object]]:
    """Build the epoch that refuses unsupported signed historical years."""
    claims = build_sead_chronology_claim_bundle_from_snapshot(
        snapshot, chronology_policy="source-calendar-v5"
    )
    return _manifest(
        claims, source_limits=True, native_orientation=True, strict_calendar=True
    ), claims


def validate_source_calendar_chronology_product(
    manifest: dict[str, object], claims: dict[str, object]
) -> None:
    """Recompute the source-calendar epoch without authenticating acquisition."""
    if manifest != _manifest(
        claims, source_limits=True, native_orientation=True, strict_calendar=True
    ):
        raise ValueError(
            "SEAD source-calendar chronology manifest does not match claims"
        )


def _manifest(
    claims: dict[str, object],
    *,
    source_limits: bool = False,
    native_orientation: bool = False,
    strict_calendar: bool = False,
) -> dict[str, object]:
    if claims.get("schema_version") != (
        "sead-chronology-claim-bundle.v5"
        if strict_calendar
        else "sead-chronology-claim-bundle.v4"
        if native_orientation
        else "sead-chronology-claim-bundle.v3"
        if source_limits
        else "sead-chronology-claim-bundle.v2"
    ) or claims.get("chronology_policy") != (
        "source-calendar-v5"
        if strict_calendar
        else "native-orientation-v4"
        if native_orientation
        else "source-limits-v3"
        if source_limits
        else "bounded-v2"
    ):
        raise ValueError("SEAD bounded chronology policy or schema is unsupported")
    _validate_claims(
        claims,
        source_limits=source_limits,
        native_orientation=native_orientation,
        strict_calendar=strict_calendar,
    )
    manifest: dict[str, object] = {
        "schema_version": "sead-source-calendar-chronology-manifest.v1"
        if strict_calendar
        else "sead-native-orientation-chronology-manifest.v1"
        if native_orientation
        else "sead-source-limit-chronology-manifest.v1"
        if source_limits
        else "sead-bounded-chronology-manifest.v1",
        "chronology_policy": "source-calendar-v5"
        if strict_calendar
        else "native-orientation-v4"
        if native_orientation
        else "source-limits-v3"
        if source_limits
        else "bounded-v2",
        "claim_bundle_schema": claims["schema_version"],
        "claim_count": claims["claim_count"],
        "claim_bundle_sha256": _digest(claims),
        "acquisition_manifest_sha256": claims["acquisition_manifest_sha256"],
        "acquisition_bundle_sha256": claims["acquisition_bundle_sha256"],
        "country_decisions_sha256": claims["country_decisions_sha256"],
        "table_payload_sha256": claims["table_payload_sha256"],
        "producer_code_identity": "external_execution_receipt_required",
    }
    return manifest


def _validate_claims(
    bundle: dict[str, object],
    *,
    source_limits: bool = False,
    native_orientation: bool = False,
    strict_calendar: bool = False,
) -> None:
    rows = bundle.get("claims")
    count = bundle.get("claim_count")
    if not isinstance(rows, list) or type(count) is not int or count != len(rows):
        raise ValueError("SEAD bounded chronology claim count is inconsistent")
    if bundle.get("selection_policy") != {
        "rule_version": "sead-retain-all-source-chronologies-v1",
        "posture": "retain_all_without_preferred_model",
    }:
        raise ValueError("SEAD bounded chronology selection policy is inconsistent")
    if bundle.get("propagation_status") != "refused" or bundle.get(
        "propagation_reason_code"
    ) not in {
        "source_classification_not_accepted",
        "observation_relations_not_captured",
    }:
        raise ValueError("SEAD bounded chronology propagation posture is inconsistent")
    types = {kind: table for _, kind, _, table in CHRONOLOGY_CLAIM_SPECS}
    row_keys = {kind: row_key for row_key, kind, _, _ in CHRONOLOGY_CLAIM_SPECS}
    source_keys = {kind: key for _, kind, key, _ in CHRONOLOGY_CLAIM_SPECS}
    identities: set[str] = set()
    native_identities: set[tuple[str, str]] = set()
    counters: dict[str, Counter[str]] = {
        field: Counter()
        for field in (
            "country_code",
            "claim_type",
            "comparability_status",
            "chronology_eligibility",
        )
    }
    reasons: Counter[str] = Counter()
    payloads = bundle.get("table_payload_sha256")
    acquisition_bundle = bundle.get("acquisition_bundle_sha256")
    if (
        not isinstance(payloads, dict)
        or any(
            not isinstance(key, str) or not _is_sha256(value)
            for key, value in payloads.items()
        )
        or not _is_sha256(bundle.get("acquisition_manifest_sha256"))
        or not _is_sha256(bundle.get("country_decisions_sha256"))
        or not isinstance(acquisition_bundle, str)
        or not _is_sha256(acquisition_bundle.removeprefix("sha256:"))
        or not isinstance(bundle.get("source_build_id"), str)
        or not bundle.get("source_build_id")
    ):
        raise ValueError("SEAD bounded chronology source digests are missing")
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("SEAD bounded chronology row is invalid")
        identity = row.get("chronology_claim_id")
        kind = row.get("claim_type")
        status = row.get("comparability_status")
        eligibility = row.get("chronology_eligibility")
        if not isinstance(identity, str) or not identity or identity in identities:
            raise ValueError("SEAD bounded chronology claim identity is invalid")
        identities.add(identity)
        if (
            row.get("schema_version")
            != (
                "sead-chronology-claim.v5"
                if strict_calendar
                else "sead-chronology-claim.v4"
                if native_orientation
                else "sead-chronology-claim.v3"
                if source_limits
                else "sead-chronology-claim.v2"
            )
            or not isinstance(kind, str)
            or kind not in types
            or row.get("source_table") != types[kind]
            or row.get("source_family") != "sead"
            or not _is_sha256(payloads.get(types[kind]))
            or row.get("source_payload_sha256") != payloads.get(types[kind])
            or row.get("acquisition_manifest_sha256")
            != bundle.get("acquisition_manifest_sha256")
            or row.get("build_id") != bundle.get("source_build_id")
        ):
            raise ValueError("SEAD bounded chronology row identity is inconsistent")
        if (
            not isinstance(status, str)
            or status not in {"comparable", "context_only", "refused", "unresolved"}
            or not isinstance(eligibility, str)
            or eligibility not in {"eligible", "refused"}
            or (eligibility == "eligible" and status != "comparable")
        ):
            raise ValueError("SEAD bounded chronology row status is invalid")
        codes = row.get("reason_codes")
        if (
            not isinstance(codes, list)
            or any(not isinstance(code, str) or not code for code in codes)
            or len(set(codes)) != len(codes)
        ):
            raise ValueError("SEAD bounded chronology reasons are invalid")
        if ("chronology_not_comparable" in codes) != (status != "comparable"):
            raise ValueError("SEAD bounded chronology reason does not match status")
        source_row = row.get("source_age_value")
        if not isinstance(source_row, dict):
            raise ValueError("SEAD bounded chronology source age is missing")
        rebuilt = normalize_sead_chronology_claims(
            [
                {
                    "site_id": row.get("source_site_id"),
                    "site_uuid": row.get("site_uuid"),
                    row_keys[kind]: [source_row],
                }
            ],
            provenance_record_id="bounded-product-validation",
            build_id="bounded-product-validation",
            bounded=True,
            source_limits=source_limits,
            native_orientation=native_orientation,
            legacy_dendro_qualifiers=not native_orientation,
            legacy_historical_years=not strict_calendar,
        )
        if len(rebuilt) != 1:
            raise ValueError("SEAD bounded chronology source row cannot be rebuilt")
        stable_id = row.get("source_record_id")
        rebuilt_id = rebuilt[0]["source_record_id"]
        if not isinstance(stable_id, str):
            raise ValueError("SEAD bounded chronology source identity is invalid")
        if rebuilt_id == "missing-0":
            raise ValueError(
                "SEAD bounded chronology cannot verify source-row order for a missing native identity"
            )
        if stable_id != rebuilt_id:
            raise ValueError("SEAD bounded chronology source identity differs")
        native_identity = (types[kind], stable_id)
        if native_identity in native_identities:
            raise ValueError("SEAD bounded chronology native identity is duplicated")
        native_identities.add(native_identity)
        if "source_native_row" in row:
            validate_native_chronology_projection(
                kind, source_keys[kind], stable_id, row["source_native_row"], source_row
            )
        subject_type, subject_id = sead_claim_subject(
            kind,
            source_row,
            analysis_entity_id=rebuilt[0]["analysis_entity_id"],
            source_record_id=stable_id,
        )
        site_uuid = clean_optional_text(row.get("site_uuid"))
        site_id = clean_optional_text(row.get("source_site_id"))
        site_key = site_uuid or f"site-{site_id or 'missing'}"
        expected_id = f"sead:{site_key}:{kind}:{stable_id}"
        expected_path = sead_source_relation_path(
            site_id=site_id,
            source_table=types[kind],
            source_key=source_keys[kind],
            source_record_id=stable_id,
            source_row=source_row,
        )
        if (
            identity != expected_id
            or row.get("subject_type") != subject_type
            or row.get("subject_id") != subject_id
            or row.get("source_relation_path") != expected_path
        ):
            raise ValueError(
                "SEAD bounded chronology claim subject or identity differs"
            )
        if any(
            row.get(field) != rebuilt[0].get(field)
            for field in (
                "source_age_type",
                "source_age_unit",
                "calibration_status",
                "younger_bp",
                "older_bp",
                "comparability_status",
                "chronology_eligibility",
                "publication_role",
                "reason_codes",
                "transformation_id",
                "propagation_eligibility",
                "propagation_reason_codes",
                "selection_status",
                "selection_rule_version",
                "analysis_entity_id",
                "analysis_value_id",
                "dataset_id",
                "sample_group_id",
                "physical_sample_id",
                "source_native_record_id",
                "original_interval_orientation",
            )
        ):
            raise ValueError(
                "SEAD bounded chronology claim differs from source-age policy"
            )
        if status == "comparable":
            younger, older = row.get("younger_bp"), row.get("older_bp")
            if (
                type(younger) is not int
                or type(older) is not int
                or not 0 <= younger <= older
            ):
                raise ValueError(
                    "SEAD bounded chronology comparable interval is invalid"
                )
        elif row.get("younger_bp") is not None or row.get("older_bp") is not None:
            raise ValueError(
                "SEAD bounded chronology noncomparable interval is invalid"
            )
        reasons.update(codes)
        for field, counter in counters.items():
            value = row.get(field)
            if value is not None and (not isinstance(value, str) or not value):
                raise ValueError("SEAD bounded chronology partition is invalid")
            counter[value or "UNASSIGNED"] += 1
    for field, counter in counters.items():
        target = {
            "country_code": "country_counts",
            "claim_type": "claim_type_counts",
            "comparability_status": "comparability_counts",
            "chronology_eligibility": "chronology_eligibility_counts",
        }[field]
        observed = bundle.get(target)
        if not _exact_counts(observed, counter):
            raise ValueError(
                "SEAD bounded chronology partition counts are inconsistent"
            )
    if not _exact_counts(bundle.get("refusal_reason_counts"), reasons):
        raise ValueError("SEAD bounded chronology reason counts are inconsistent")


def _exact_counts(observed: object, expected: Counter[str]) -> bool:
    return (
        isinstance(observed, dict)
        and all(
            isinstance(key, str) and type(value) is int and value >= 0
            for key, value in observed.items()
        )
        and observed == dict(expected)
    )


def _is_sha256(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(char in "0123456789abcdef" for char in value)
    )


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
