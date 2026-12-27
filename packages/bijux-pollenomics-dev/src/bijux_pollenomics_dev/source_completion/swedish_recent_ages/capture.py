"""Capture the retained Swedish signed-age frame under scoped source use."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from decimal import Decimal
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)
from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal

from ..swedish_source_use.neotoma_chronology import materialize_selected_chronology
from .authorized_claims import reconcile_authorized_claims, same_native_value
from .authorized_support import reconcile_authorized_support
from .collection_dates import collection_year_relation
from .review import review_signed_claims
from .transfer import transfer_comparison
from .windows import recent_window


def _age_presence(
    fields: Mapping[str, Any], reconciled: Mapping[str, dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Summarize already reconciled native occurrences without selecting ages."""

    def typed_or_numeric(claim: dict[str, Any]) -> bool:
        payload = claim["source_payload"]
        age_type = payload.get("agetype")
        if isinstance(age_type, str) and bool(age_type.strip()):
            return True
        return any(
            type(value) is int
            or (type(value) is float and math.isfinite(value))
            or (isinstance(value, Decimal) and value.is_finite())
            for key in ("age", "ageyounger", "ageolder")
            for value in (payload.get(key),)
        )

    result = {}
    for sample_id, bound in reconciled.items():
        native = fields["sample_ages"][sample_id.removeprefix("neotoma:sample:")]
        values = native["value"] if isinstance(native["value"], list) else []
        result[sample_id] = {
            "dataset_id": f"neotoma:dataset:{fields['dataset_id']}",
            "collection_unit_id": f"neotoma:collection-unit:{fields['collection_unit_id']}",
            "site_id": f"neotoma:site:{fields['site_id']}",
            "ages_present": bound["ages_present"],
            "ages_null": bound["ages_null"],
            "native_age_occurrences": len(values),
            "normalized_age_occurrences": len(bound["claims"]),
            "typed_or_numeric_age_occurrences": sum(
                typed_or_numeric(claim) for claim in bound["claims"]
            ),
            "null_valued_age_occurrences": sum(
                any(
                    key in claim["source_payload"]
                    and claim["source_payload"][key] is None
                    for key in ("agetype", "age", "ageyounger", "ageolder")
                )
                and all(
                    claim["source_payload"].get(key) is None
                    for key in ("agetype", "age", "ageyounger", "ageolder")
                )
                for claim in bound["claims"]
            ),
            "native_correspondence_verified": True,
        }
    return result


def capture_signed_frame(
    raw_root: Path,
    relational_root: Path,
    screen_path: Path,
    screen_sha256: str,
    *,
    policy_bytes: bytes,
    capture_receipt_bytes: bytes,
    trusted_capture_sha256: str,
    public_responses: Mapping[int, bytes],
    historical_records: Path,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
    transfer_protocol_path: Path | None = None,
    transfer_protocol_sha256: str | None = None,
    include_native_age_presence: bool = False,
) -> dict[str, Any]:
    """Reconcile the complete assigned-SE screen to licensed native age arrays.

    The source screen is historical and must be independently pinned. The
    returned account is private, and does not select a chronology or authorize
    publication. Unassigned-country source rows are outside this frame.
    """
    if re.fullmatch(r"[0-9a-f]{64}", screen_sha256) is None:
        raise ValueError("An exact retained screen digest is required")
    screen_bytes = read_regular_file(screen_path, max_bytes=128 * 1024 * 1024)
    if sha256(screen_bytes).hexdigest() != screen_sha256:
        raise ValueError("Retained screen differs from its pin")
    screen = json.loads(screen_bytes)
    if not isinstance(screen, dict) or not isinstance(
        screen.get("sample_decisions"), list
    ):
        raise ValueError("Retained screen decisions are unavailable")
    evidence = read_neotoma_evidence(raw_root, relational_root)
    manifest = evidence.manifest()
    if (
        screen.get("source_snapshot_id") != manifest.get("source_snapshot_id")
        or screen.get("normalized_build_id") != manifest.get("build_id")
        or screen.get("raw_manifest_sha256")
        != dict(evidence.raw_files).get("manifest.json")
        or screen.get("normalized_manifest_sha256")
        != sha256(evidence.manifest_bytes).hexdigest()
    ):
        raise ValueError("Retained screen and source identities differ")
    samples = [row.payload() for row in evidence.rows("samples")]
    selected = [row for row in samples if row.get("country_code") == "SE"]
    targets: dict[int, list[int]] = defaultdict(list)
    for sample in selected:
        dataset, sid = sample.get("dataset_id"), sample.get("sample_id")
        if not isinstance(dataset, str) or not isinstance(sid, str):
            raise ValueError("Assigned sample source identity is unavailable")
        dataset_id = dataset.removeprefix("neotoma:dataset:")
        sample_id = sid.removeprefix("neotoma:sample:")
        if (
            dataset != f"neotoma:dataset:{dataset_id}"
            or sid != f"neotoma:sample:{sample_id}"
            or not dataset_id.isascii()
            or not dataset_id.isdecimal()
            or dataset_id.startswith("0")
            or not sample_id.isascii()
            or not sample_id.isdecimal()
            or sample_id.startswith("0")
        ):
            raise ValueError("Assigned sample source identity is invalid")
        targets[int(dataset_id)].append(int(sample_id))
    roster = {key: tuple(sorted(values)) for key, values in targets.items()}
    granted, refused = materialize_selected_chronology(
        evidence,
        roster,
        policy_bytes=policy_bytes,
        capture_receipt_bytes=capture_receipt_bytes,
        trusted_capture_sha256=trusted_capture_sha256,
        public_responses=public_responses,
        historical_records=historical_records,
        purpose="swedish-chronology-review",
        reviewer_records=reviewer_records,
        reviewer_context=reviewer_context,
        verify_reviewer=verify_reviewer,
    )
    if refused or set(granted) != set(roster):
        raise SourceUseRefusal(
            f"Assigned source chronology was refused for datasets: {sorted(refused)}"
        )
    claims = [row.payload() for row in evidence.rows("age_claims")]
    by_dataset: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for claim in claims:
        if claim.get("subject_type") == "sample" and claim.get("country_code") == "SE":
            by_dataset[str(claim.get("dataset_id"))].append(claim)
    units = [row.payload() for row in evidence.rows("collection_units")]
    by_unit = {row["collection_unit_id"]: row for row in units}
    if len(by_unit) != len(units):
        raise ValueError("Collection unit source identities are duplicated")
    models = [row.payload() for row in evidence.rows("chronologies")]
    by_model = {row["chronology_id"]: row for row in models}
    if len(by_model) != len(models):
        raise ValueError("Chronology model source identities are duplicated")
    authorities = {}
    native_age_presence: dict[str, dict[str, Any]] = {}
    for target_dataset, result in granted.items():
        fields = result.value
        dataset_name = f"neotoma:dataset:{target_dataset}"
        dataset_claims = by_dataset.pop(dataset_name, [])
        reconciled = reconcile_authorized_claims(fields, dataset_claims)
        if include_native_age_presence:
            native_age_presence.update(_age_presence(fields, reconciled))
        dataset_samples = [
            row for row in selected if row.get("dataset_id") == dataset_name
        ]
        checked_models: set[str] = set()
        for claim in dataset_claims:
            model_id = claim.get("chronology_id")
            if model_id is None:
                continue
            model = by_model.get(model_id)
            if not isinstance(model_id, str) or not isinstance(model, dict):
                raise ValueError("Age claim chronology owner is unavailable")
            source_model = model.get("source_payload")
            source_claim = claim.get("source_payload")
            if (
                not isinstance(source_model, dict)
                or not isinstance(source_claim, dict)
                or not same_native_value(
                    source_claim.get("chronologyid"), source_model.get("chronologyid")
                )
            ):
                raise ValueError("Age claim chronology reference differs from source")
            if model_id not in checked_models:
                reconcile_authorized_support(fields, dataset_samples, model)
                checked_models.add(model_id)
        unit = by_unit.get(f"neotoma:collection-unit:{fields['collection_unit_id']}")
        native = fields.get("collection_date")
        if (
            not isinstance(unit, dict)
            or not isinstance(unit.get("source_payload"), dict)
            or not isinstance(native, dict)
            or unit.get("site_id") != f"neotoma:site:{fields['site_id']}"
        ):
            raise ValueError("Authorized collection date owner is unavailable")
        payload = unit["source_payload"]
        if native.get("present") != ("colldate" in payload) or not same_native_value(
            native.get("value"), payload.get("colldate")
        ):
            raise ValueError("Collection date differs from the authorized source")
        authorities[str(target_dataset)] = {
            "sources": [asdict(source) for source in result.plan.sources],
            "purpose": result.plan.purpose,
            "records": [asdict(record) for record in result.authorities],
        }
    if by_dataset:
        raise ValueError("An assigned age claim lacks authorized dataset ownership")
    transfer = None
    if transfer_protocol_path is not None or transfer_protocol_sha256 is not None:
        if (
            transfer_protocol_path is None
            or not isinstance(transfer_protocol_sha256, str)
            or re.fullmatch(r"[0-9a-f]{64}", transfer_protocol_sha256) is None
        ):
            raise ValueError("A pinned transfer protocol is required")
        protocol_bytes = read_regular_file(
            transfer_protocol_path, max_bytes=8 * 1024 * 1024
        )
        if sha256(protocol_bytes).hexdigest() != transfer_protocol_sha256:
            raise ValueError("Transfer protocol differs from its pin")
        protocol = json.loads(protocol_bytes)
        if (
            not isinstance(protocol, dict)
            or not isinstance(protocol.get("targets"), list)
            or not protocol["targets"]
        ):
            raise ValueError("Transfer protocol targets are unavailable")
        targets_for_transfer = protocol["targets"]
        selected_datasets = {
            target.get("dataset_id")
            for target in targets_for_transfer
            if isinstance(target, dict)
        }
        transfer_samples = [
            row for row in selected if row.get("dataset_id") in selected_datasets
        ]
        transfer_claims = [
            row for row in claims if row.get("dataset_id") in selected_datasets
        ]
        model_ids = {
            row.get("chronology_id")
            for row in transfer_claims
            if row.get("is_default_chronology") is True
        }
        relevant_models = [
            row for row in models if row.get("chronology_id") in model_ids
        ]
        for transfer_dataset in selected_datasets:
            if not isinstance(transfer_dataset, str) or not transfer_dataset.startswith(
                "neotoma:dataset:"
            ):
                raise ValueError("Transfer protocol dataset identity is invalid")
            native_id = int(transfer_dataset.removeprefix("neotoma:dataset:"))
            if native_id not in granted:
                raise SourceUseRefusal("Transfer dataset has no chronology authority")
            selected_samples = [
                row
                for row in transfer_samples
                if row.get("dataset_id") == transfer_dataset
            ]
            unit_ids = {row.get("collection_unit_id") for row in selected_samples}
            for model in relevant_models:
                if model.get("collection_unit_id") in unit_ids:
                    reconcile_authorized_support(
                        granted[native_id].value, selected_samples, model
                    )
        transfer = transfer_comparison(
            transfer_samples,
            transfer_claims,
            units,
            relevant_models,
            targets_for_transfer,
        )
        transfer["source_use_status"] = "private_chronology_review_authorized"
        transfer["protocol_sha256"] = transfer_protocol_sha256
        if (
            read_regular_file(transfer_protocol_path, max_bytes=8 * 1024 * 1024)
            != protocol_bytes
        ):
            raise ValueError("Transfer protocol changed during capture")
    review = review_signed_claims(samples, screen["sample_decisions"], claims)
    by_claim = {row["chronology_claim_id"]: row for row in claims}
    if len(by_claim) != len(claims):
        raise ValueError("Source claim identities are duplicated")
    for sample in review["samples"]:
        unit = by_unit[sample["collection_unit_id"]]
        for row in sample["claims"]:
            claim = by_claim[row["claim_id"]]
            row["point_window"] = recent_window(claim)
            collection_date = unit["source_payload"].get("colldate")
            if (
                row["classification"] == "unresolved_source_interval"
                and claim["source_age_value"] is None
            ):
                row["collection_year_relation"] = {
                    "source_calendar_year_approximate": None,
                    "collection_date": collection_date,
                    "relation": "source_point_unavailable",
                    "chronology_selected": False,
                    "scientific_admission": False,
                }
            else:
                row["collection_year_relation"] = collection_year_relation(
                    claim["source_age_value"], collection_date
                )
    evidence.assert_unchanged()
    if read_regular_file(screen_path, max_bytes=128 * 1024 * 1024) != screen_bytes:
        raise ValueError("Retained screen changed during capture")
    return {
        **(
            {"native_age_presence": native_age_presence}
            if include_native_age_presence
            else {}
        ),
        "schema_version": "swedish-recent-source-claims.v1",
        "source_snapshot_id": manifest["source_snapshot_id"],
        "raw_manifest_sha256": screen["raw_manifest_sha256"],
        "normalized_manifest_sha256": screen["normalized_manifest_sha256"],
        "screen_sha256": screen_sha256,
        "source_authority_sha256": trusted_capture_sha256,
        "owner_evidence_status": evidence.owner_evidence_status,
        "rights": "private_chronology_review_only",
        "source_use_authorities": authorities,
        "transfer": transfer,
        "source_scope": "assigned Swedish screen; unassigned register sites not evaluated",
        "review": review,
    }
