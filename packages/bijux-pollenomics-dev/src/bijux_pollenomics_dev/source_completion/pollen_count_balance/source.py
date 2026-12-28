"""Construct the complete registered sample ledger through governed Neotoma readers."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.analysis.lra.materialization.counts import assess_count
from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
    validate_observation_projection,
)
from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)

from ..swedish_source_use.neotoma_json import native_json_text
from ..swedish_source_use.purposes import (
    CEREAL_CROSSWALK_DATASETS,
    CEREAL_SOURCE_CROSSWALK,
    OBSERVED_PROFILES,
)
from .access import capture_access
from .denominators import dataset_constraints
from .licensed_native import materialize_count_details
from .measurements import classify_measurement, summarize_sample
from .native import native_tokens, observation_token
from .schema import OBSERVATION_TEXT, SOURCE_JSON


def require_register_sources(
    provenance: dict[str, Any],
    manifest: dict[str, Any],
    manifest_bytes: bytes,
    screen: dict[str, Any],
    screen_bytes: bytes,
) -> None:
    """A register, screen and raw materialization must name one frozen source."""
    if (
        provenance["source_snapshot"] != manifest["source_snapshot_id"]
        or provenance["relational_manifest_sha256"]
        != sha256(manifest_bytes).hexdigest()
        or provenance["screen_sha256"] != sha256(screen_bytes).hexdigest()
        or screen["source_snapshot_id"] != manifest["source_snapshot_id"]
        or screen["normalized_manifest_sha256"] != sha256(manifest_bytes).hexdigest()
        or screen["normalized_build_id"] != manifest["build_id"]
    ):
        raise ValueError("Register, screen and source authority identities differ")


def collect(
    raw_root: Path,
    normalized_root: Path,
    register: Path,
    register_sha256: str,
    retained_screen: Path,
    *,
    policy: Path,
    capture_receipt: Path,
    trusted_capture_sha256: str,
    public_responses: Path,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
    historical_records: Path | None = None,
    purpose: str = "swedish-count-balance",
) -> dict[str, Any]:
    """Keep actual reader decisions, original numeric tokens and every register sample."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    from ..swedish_register.coverage import coverage

    register_bytes = read_regular_file(register, max_bytes=64 * 1024 * 1024)
    if sha256(register_bytes).hexdigest() != register_sha256:
        raise ValueError("Register differs from its declared identity")
    table = pq.read_table(pa.BufferReader(register_bytes))
    register_coverage = coverage(table)
    provenance = register_coverage["provenance"]
    register_rows = table.to_pylist()
    samples = {r["sample_id"]: r for r in register_rows if r["entity_kind"] == "sample"}
    datasets = {
        r["dataset_id"]: r for r in register_rows if r["entity_kind"] == "dataset"
    }
    crosswalk_scope = purpose == CEREAL_SOURCE_CROSSWALK
    if crosswalk_scope:
        selected = {
            f"neotoma:dataset:{identity}" for identity in CEREAL_CROSSWALK_DATASETS
        }
        if not selected.issubset(datasets):
            raise ValueError("Krageholm crosswalk requires both registered datasets")
        datasets = {key: value for key, value in datasets.items() if key in selected}
        samples = {
            key: value
            for key, value in samples.items()
            if value["dataset_id"] in selected
        }
    screen_bytes = read_regular_file(retained_screen, max_bytes=128 * 1024 * 1024)
    retained = json.loads(screen_bytes)
    evidence = read_neotoma_evidence(raw_root, normalized_root)
    manifest = evidence.manifest()
    require_register_sources(
        provenance, manifest, evidence.manifest_bytes, retained, screen_bytes
    )
    retained_decisions = {r["sample_id"]: r for r in retained["sample_decisions"]}
    if any(
        key not in retained_decisions
        or any(
            retained_decisions[key][field] != row[field]
            for field in (
                "dataset_id",
                "collection_unit_id",
                "site_id",
                "country_code",
                "screen_status",
            )
        )
        for key, row in samples.items()
    ):
        raise ValueError("Register sample differs from its retained screen decision")
    dataset_ids = tuple(
        sorted(int(key.removeprefix("neotoma:dataset:")) for key in datasets)
    )
    access = capture_access(
        evidence,
        dataset_ids,
        policy=policy,
        capture_receipt=capture_receipt,
        trusted_capture_sha256=trusted_capture_sha256,
        public_responses=public_responses,
        reviewer_records=reviewer_records,
        reviewer_context=reviewer_context,
        verify_reviewer=verify_reviewer,
        purpose=purpose,
    )
    access = materialize_count_details(
        evidence,
        access,
        historical_records=historical_records,
        reviewer_records=reviewer_records,
        reviewer_context=reviewer_context,
        verify_reviewer=verify_reviewer,
    )
    permitted_ids = {f"neotoma:dataset:{key}" for key in access.permitted}
    actual_samples = {
        r.payload()["sample_id"]: r.payload() for r in evidence.rows("samples")
    }
    for key, sample in samples.items():
        actual = actual_samples.get(key)
        if actual is None or any(
            actual[k] != sample[k]
            for k in ("dataset_id", "collection_unit_id", "site_id", "country_code")
        ):
            raise ValueError("Registered sample differs from the actual source reader")
    permitted_samples = {
        key: row for key, row in samples.items() if row["dataset_id"] in permitted_ids
    }
    guarded_sample_ids = {
        f"neotoma:sample:{identity}"
        for result in access.permitted.values()
        for identity in result.value
    }
    if guarded_sample_ids != permitted_samples.keys():
        raise ValueError(
            "Guarded count sample roster differs from the registered sources"
        )
    native = native_tokens(evidence, permitted_samples)
    observations = []
    by_sample: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen: set[str] = set()
    projected_seen: set[str] = set()
    metadata_seen: set[str] = set()
    for source in evidence.rows("observations"):
        row = source.payload()
        if row["sample_id"] not in samples:
            continue
        owner = samples[row["sample_id"]]
        if any(
            row[key] != owner[key]
            for key in ("dataset_id", "collection_unit_id", "site_id", "country_code")
        ):
            raise ValueError("Observation metadata differs from its registered owner")
        identity = row["observation_id"]
        if not isinstance(identity, str) or identity in metadata_seen:
            raise ValueError("Observation metadata identity is absent or repeated")
        metadata_seen.add(identity)
        if row["dataset_id"] not in permitted_ids:
            reason = access.refusals[
                int(row["dataset_id"].removeprefix("neotoma:dataset:"))
            ]
            item = {
                **dict.fromkeys(OBSERVATION_TEXT),
                **dict.fromkeys(SOURCE_JSON),
                **{
                    key: row[key]
                    for key in (
                        "observation_id",
                        "sample_id",
                        "dataset_id",
                        "collection_unit_id",
                        "site_id",
                        "country_code",
                    )
                },
                "source_use_status": "blocked",
                "source_use_reason": reason,
                "accounting_disposition": "source_use_blocked",
                "reader_count_reasons": ["source_use_authority_unresolved"],
                "denominator_admission": "not_admitted",
                "source_locator": json.dumps(source.locator(), sort_keys=True),
            }
        else:
            token = observation_token(row, native, seen)
            validate_observation_projection(row, projected_seen)
            assessment = assess_count(row)
            record = {
                "source_observation": row,
                "source_locator": source.locator(),
                "count_status": assessment.status,
                "typed_count": assessment.exact_count,
                "count_reason_codes": [assessment.reason] if assessment.reason else [],
            }
            item = classify_measurement(
                record, token["numeric_token"], value_present=token["value_present"]
            )
            item["source_use_status"] = "permitted"
            item["source_use_reason"] = None
            item["native_source_locator"] = json.dumps(token["locator"], sort_keys=True)
            item["native_payload_sha256"] = token["payload_digest"]
        item["retained_screen_status"] = owner["screen_status"]
        item["current_screen_status"] = "not_reassessed_for_observed_counts"
        observations.append(item)
        by_sample[row["sample_id"]].append(item)
    if seen != native.keys():
        raise ValueError(
            "Projected observations do not cover the permitted native frame"
        )
    metadata_values = {
        identity: result.value for identity, result in access.metadata.items()
    }
    sample_rows = []
    for key, row in sorted(samples.items()):
        permitted = row["dataset_id"] in permitted_ids
        sample_reason = (
            None
            if permitted
            else access.refusals[
                int(row["dataset_id"].removeprefix("neotoma:dataset:"))
            ]
        )
        summary = summarize_sample(
            {**row, "source_use_reason": sample_reason},
            by_sample[key],
            source_use_status="permitted" if permitted else "blocked",
        )
        summary["current_screen_status"] = "not_reassessed_for_observed_counts"
        metadata = metadata_values.get(
            int(row["dataset_id"].removeprefix("neotoma:dataset:"))
        )
        summary["source_sample_support"] = (
            native_json_text(metadata["samples"][key.removeprefix("neotoma:sample:")])
            if metadata is not None
            else None
        )
        if purpose == OBSERVED_PROFILES:
            summary["retained_comparable_age_claim_ids"] = retained_decisions[key][
                "owned_comparable_age_claim_ids"
            ]
            summary["retained_screen_reason_codes"] = retained_decisions[key][
                "reason_codes"
            ]
        sample_rows.append(summary)
    digitized_datasets = {
        row["dataset_id"]
        for row in observations
        if isinstance(row["source_unit"], str)
        and row["source_unit"].strip() == "NISP digitized"
    }
    constraints = []
    for key, owner in sorted(datasets.items()):
        identity = int(key.removeprefix("neotoma:dataset:"))
        metadata = metadata_values.get(identity)
        if metadata is None:
            constraint = {
                "dataset_id": key,
                "collection_unit_id": owner["collection_unit_id"],
                "site_id": owner["site_id"],
                "country_code": owner["country_code"],
                "terrestrial_sum_status": "source_method_metadata_unresolved",
                "original_terrestrial_sum": None,
                "denominator_admission": "not_admitted",
            }
        else:
            fields = metadata["dataset"]
            constraint = dataset_constraints(
                {
                    **owner,
                    "source_payload": {
                        name: fields[name]["value"] for name in ("datasetnotes", "doi")
                    },
                },
                has_digitized=key in digitized_datasets,
            )
            constraint["source_attribution"] = fields["datasetpi"]
        constraint["source_use_status"] = (
            "permitted" if key in permitted_ids else "blocked"
        )
        constraint["metadata_use_status"] = (
            "permitted" if metadata is not None else "unresolved"
        )
        constraints.append(constraint)
    if sum(r["observation_rows"] for r in sample_rows) != len(observations):
        raise ValueError("Per-sample count balance does not reconcile")
    worked = {}
    for name in (
        "native_pollen_integer_candidate",
        "digitized_pollen_integer_candidate",
        "reader_refused",
    ):
        matches = [
            r
            for r in observations
            if r["country_code"] == "SE" and r["accounting_disposition"] == name
        ]
        if matches:
            worked[name] = matches[0]
    fractional = [
        r
        for r in observations
        if r["country_code"] == "SE"
        and r["numeric_status"] == "fractional"
        and r["native_pollen_status"] == "literal_source_pollen"
    ]
    if fractional:
        worked["fractional_pollen"] = fractional[0]
    evidence.assert_unchanged()
    access.assert_unchanged()
    if (
        read_regular_file(register, max_bytes=64 * 1024 * 1024) != register_bytes
        or read_regular_file(retained_screen, max_bytes=128 * 1024 * 1024)
        != screen_bytes
    ):
        raise ValueError("Register or retained screen changed during the audit")
    return {
        **(
            {
                "profile_source_metadata": {
                    f"neotoma:dataset:{identity}": value
                    for identity, value in metadata_values.items()
                }
            }
            if purpose == OBSERVED_PROFILES
            else {}
        ),
        "samples": sample_rows,
        "observations": observations,
        "denominator_constraints": constraints,
        "source_snapshot_id": manifest["source_snapshot_id"],
        "worked_measurements": worked,
        "source_inputs": evidence.input_records(),
        "register_sha256": register_sha256,
        "retained_screen_sha256": sha256(screen_bytes).hexdigest(),
        "current_screen_status": "not_reassessed_for_observed_counts",
        "source_use": access.receipt(),
        "historical_full_frame_numeric_replay": (
            "out_of_scope_for_krageholm_crosswalk"
            if crosswalk_scope
            else "all_registered_sources_authorized"
            if not access.refusals
            else "not_reproduced; sources without effective authority retain metadata-only blocked rows"
        ),
        "register_coverage": register_coverage,
        "counts": {
            "samples": len(sample_rows),
            "observations": len(observations),
            "datasets": len(datasets),
            "permitted_datasets": len(access.permitted),
            "blocked_datasets": len(access.refusals),
            "permitted_samples": len(permitted_samples),
            "blocked_samples": len(samples) - len(permitted_samples),
            "permitted_observations": len(seen),
            "blocked_observation_metadata_rows": len(observations) - len(seen),
        },
        ("outside_selected_scope" if crosswalk_scope else "outside_register_scope"): {
            "materialized_samples": manifest["surfaces"]["samples"]["row_count"]
            - len(samples),
            "materialized_observations": manifest["surfaces"]["observations"][
                "row_count"
            ]
            - len(observations),
        },
        "countries": {
            country: {
                "samples": sum(r["country_code"] == country for r in sample_rows),
                "observations": sum(r["country_code"] == country for r in observations),
            }
            for country in sorted({r["country_code"] for r in sample_rows})
        },
        "accounting_dispositions": dict(
            Counter(r["accounting_disposition"] for r in observations)
        ),
        "scope": "Source observation accounting, not an approved terrestrial pollen sum, measured grain count, or LRA admission.",
        "numerical_precision_scope": "Exact tokens in the retained raw JSON, not original measured rounding precision.",
    }
