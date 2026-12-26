"""Source-wide Neotoma pollen/count/age prerequisites, without LRA admission."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import json
import math
from typing import Any, cast

from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import digest
from bijux_pollenomics.collection.sources.neotoma.relational.variables import (
    variable_id,
)
from bijux_pollenomics.evidence.sources.neotoma.contract import COUNTRY_CODES

from ..counts import assess_nonnegative_integer
from ..models import canonical_bytes
from ..reading import NeotomaEvidence
from .accounting import source_accounting
from .series import source_element_status
from .swedish_occurrences import swedish_native_occurrences


@dataclass(frozen=True)
class NeotomaPollenScreen:
    """Canonical, source-bound prerequisite partition; no numerical request."""

    canonical_json: bytes
    result_digest: str

    def as_dict(self) -> dict[str, Any]:
        """Return an independent copy of the source-wide partition."""
        return cast(dict[str, Any], json.loads(self.canonical_json))


def validate_observation_projection(row: dict[str, Any], seen: set[str]) -> None:
    """Keep each projected source occurrence bound to its sample and payload."""
    sample_id = row.get("sample_id")
    identity = row.get("observation_id")
    payload = row.get("source_payload")
    if (
        not isinstance(sample_id, str)
        or not sample_id.startswith("neotoma:sample:")
        or not sample_id.removeprefix("neotoma:sample:")
    ):
        raise ValueError("Invalid source observation sample identity")
    if not isinstance(identity, str) or not isinstance(payload, dict):
        raise ValueError("Invalid source observation identity")
    expected_fields = {
        "source_taxon_id": payload.get("taxonid"),
        "source_reported_name": payload.get("variablename"),
        "source_element": payload.get("element"),
        "source_element_type": payload.get("elementtype"),
        "source_ecological_group": payload.get("ecologicalgroup"),
        "source_taxon_group": payload.get("taxongroup"),
        "source_context": payload.get("context"),
        "variable_id": variable_id(payload),
        "source_denominator": None,
        "denominator_status": "not_provided_by_source",
    }
    if any(
        key not in row or canonical_bytes(row[key]) != canonical_bytes(value)
        for key, value in expected_fields.items()
    ):
        raise ValueError("Source observation projection differs from native payload")
    prefix = f"neotoma:observation:{sample_id.removeprefix('neotoma:sample:')}:{digest(payload)[:20]}:"
    occurrence = identity[len(prefix) :] if identity.startswith(prefix) else ""
    if (
        not occurrence.isascii()
        or not occurrence.isdecimal()
        or occurrence.startswith("0")
    ):
        raise ValueError("Source observation identity differs from sample or payload")
    if identity in seen:
        raise ValueError("Duplicate source observation identity")
    seen.add(identity)


def _comparable_owned_claim(projected: dict[str, Any]) -> bool:
    """Use only a typed, bounded age claim owned by its source sample."""
    claim = cast(dict[str, Any], projected["source_claim"])
    younger, older = claim.get("younger_bp"), claim.get("older_bp")
    return (
        not projected["ownership_mismatches"]
        and claim.get("comparability_status") == "comparable"
        and isinstance(claim.get("source_age_type"), str)
        and bool(claim["source_age_type"].strip())
        and isinstance(younger, (int, float))
        and not isinstance(younger, bool)
        and isinstance(older, (int, float))
        and not isinstance(older, bool)
        and math.isfinite(younger)
        and math.isfinite(older)
        and younger <= older
    )


def sample_screen_decision(
    record: dict[str, Any],
    *,
    observation_counts: Mapping[str, int],
    source_locator: dict[str, object],
    source_owner_status: str | None,
    require_source_owner: bool,
) -> dict[str, Any]:
    """Apply the source sample prerequisite policy without admitting an LRA input.

    The caller supplies counts and owner status from its independently validated
    source frame; this function does not authenticate or select that frame.
    """
    sample = cast(dict[str, Any], record["source_sample"])
    projected_claims = cast(list[dict[str, Any]], record["chronology"]["claims"])
    owned_comparable = sorted(
        str(projected["source_claim"]["chronology_claim_id"])
        for projected in projected_claims
        if _comparable_owned_claim(projected)
    )
    count_lead = observation_counts.get("count_candidate_observations", 0) > 0
    pollen_lead = observation_counts.get("pollen_count_observations", 0) > 0
    reasons = []
    if require_source_owner and source_owner_status != "accepted":
        reasons.append("selected_source_owner_not_accepted")
    if not count_lead:
        reasons.append("no_numeric_count_candidate")
    elif not pollen_lead:
        reasons.append("no_agreeing_pollen_labelled_count")
    if not owned_comparable:
        reasons.append("no_sample_owned_comparable_typed_age")
    return {
        "sample_id": sample["sample_id"],
        "country_code": str(sample["country_code"]),
        "dataset_id": sample["dataset_id"],
        "collection_unit_id": sample["collection_unit_id"],
        "site_id": sample["site_id"],
        "source_locator": source_locator,
        "observation_count": observation_counts.get("observations", 0),
        "count_candidate_observations": observation_counts.get(
            "count_candidate_observations", 0
        ),
        "pollen_count_observations": observation_counts.get(
            "pollen_count_observations", 0
        ),
        "owned_comparable_age_claim_ids": owned_comparable,
        "source_quality": record["chronology"]["source_quality"],
        "screen_status": "necessary_candidate" if not reasons else "refused",
        "reason_codes": reasons,
        "lra_admission_status": "refused",
    }


def assess_neotoma_pollen_screen(evidence: NeotomaEvidence) -> NeotomaPollenScreen:
    """Screen every source sample for necessary pollen/count/age evidence.

    A count with two agreeing source pollen labels and a separate comparable
    sample-owned age are leads for review, not a known pollen denominator or
    a selected chronology.  This projection keeps every refusal in its original
    source country partition, including unassigned source geography.
    """
    evidence.assert_unchanged()
    accounting = source_accounting(evidence, None)
    expected_swedish, native_totals, native_ages, native_models = (
        swedish_native_occurrences(evidence, accounting.indexes["samples"])
    )
    actual_swedish: Counter[tuple[str, str]] = Counter()
    selected_observation_ids: set[str] = set()
    projected_totals: Counter[tuple[str, str]] = Counter()
    for source in accounting.indexes["samples"].values():
        country = source.payload()["country_code"]
        if country in {"SE", "UNASSIGNED"}:
            projected_totals[(country, "samples")] += 1
    manifest = evidence.manifest()
    by_sample: dict[str, Counter[str]] = defaultdict(Counter)
    by_country: dict[str, Counter[str]] = {
        country: Counter() for country in COUNTRY_CODES
    }
    total_observations = 0
    label_statuses: Counter[str] = Counter()
    count_refusals: Counter[str] = Counter()
    seen_observations: set[str] = set()
    for source in evidence.rows("observations"):
        validate_observation_projection(source.payload(), seen_observations)
        record = accounting.observation(source)
        observation = cast(dict[str, Any], record["source_observation"])
        sample_id = str(observation["sample_id"])
        country = str(observation["country_code"])
        if country in {"SE", "UNASSIGNED"}:
            actual_swedish[(sample_id, digest(observation["source_payload"]))] += 1
            selected_observation_ids.add(observation["observation_id"])
            projected_totals[(country, "observation_rows")] += 1
            native = observation["source_payload"]
            count, _ = assess_nonnegative_integer(native.get("value"))
            if native.get("units") == "NISP" and count is not None:
                projected_totals[(country, "NISP_integer_rows")] += 1
                projected_totals[(country, "NISP_integer_sum")] += count
        sample_counts = by_sample[sample_id]
        country_counts = by_country[country]
        total_observations += 1
        sample_counts["observations"] += 1
        country_counts["observations"] += 1
        if record["count_status"] != "count_candidate":
            sample_counts["refused_count_observations"] += 1
            country_counts["refused_count_observations"] += 1
            for reason in cast(list[str], record["count_reason_codes"]):
                count_refusals[reason] += 1
            continue
        sample_counts["count_candidate_observations"] += 1
        country_counts["count_candidate_observations"] += 1
        status = source_element_status(
            observation.get("source_element"),
            observation.get("source_element_type"),
        )
        label_statuses[status] += 1
        country_counts[f"count_label_{status}"] += 1
        if status == "source_label_pollen":
            sample_counts["pollen_count_observations"] += 1
            country_counts["pollen_count_observations"] += 1

    if actual_swedish != expected_swedish:
        raise ValueError("Swedish source observation occurrences differ")
    expected_ids = {
        f"neotoma:observation:{sample_id.removeprefix('neotoma:sample:')}:{payload_digest[:20]}:{ordinal}"
        for (sample_id, payload_digest), multiplicity in expected_swedish.items()
        for ordinal in range(1, multiplicity + 1)
    }
    if selected_observation_ids != expected_ids:
        raise ValueError("Swedish source observation ordinals differ")
    if projected_totals != native_totals:
        raise ValueError("Swedish source row, sample or NISP count totals differ")

    projected_ages: Counter[tuple[str, str]] = Counter()
    age_ordinals: dict[tuple[str, str], set[int]] = defaultdict(set)
    for sample_id, sample_source in accounting.indexes["samples"].items():
        if sample_source.payload()["country_code"] in {"SE", "UNASSIGNED"}:
            for claim in accounting.claims.get(sample_id, []):
                row = claim.payload()
                native_payload = row.get("source_payload")
                if not isinstance(native_payload, dict):
                    raise ValueError("Swedish source age payload is missing")
                native_payload_digest = digest(native_payload)
                projected_ages[(sample_id, native_payload_digest)] += 1
                dataset_id = sample_source.payload()["dataset_id"]
                if row.get("dataset_id") == dataset_id:
                    key = digest(
                        {
                            "sample_id": sample_id,
                            "dataset_id": dataset_id,
                            "source_payload": native_payload,
                        }
                    )[:24]
                    prefix = f"neotoma:age-claim:{key}:"
                    identity = row.get("chronology_claim_id")
                    suffix = (
                        identity[len(prefix) :]
                        if isinstance(identity, str) and identity.startswith(prefix)
                        else ""
                    )
                    if (
                        not suffix.isascii()
                        or not suffix.isdecimal()
                        or suffix.startswith("0")
                    ):
                        raise ValueError("Swedish source age identity differs")
                    ordinal = int(suffix)
                    if (
                        row.get("source_relation_path")
                        != f"{dataset_id}/{sample_id}/ages/{key}:{ordinal}"
                    ):
                        raise ValueError("Swedish source age identity differs")
                    age_ordinals[(sample_id, native_payload_digest)].add(ordinal)
    for age_key, ordinals in age_ordinals.items():
        if ordinals != set(range(1, projected_ages[age_key] + 1)):
            raise ValueError("Swedish source age ordinals differ")
    if projected_ages != native_ages:
        raise ValueError("Swedish source sample age occurrences differ")

    selected_units = {
        source.payload()["collection_unit_id"]
        for source in accounting.indexes["samples"].values()
        if source.payload()["country_code"] in {"SE", "UNASSIGNED"}
    }
    for model in accounting.indexes["chronologies"].values():
        row = model.payload()
        if (
            row.get("country_code") in {"SE", "UNASSIGNED"}
            and row.get("collection_unit_id") in selected_units
        ):
            native_payload = row.get("source_payload")
            unit = row.get("collection_unit_id")
            if (
                not isinstance(native_payload, dict)
                or not isinstance(unit, str)
                or (unit, digest(native_payload)) not in native_models
            ):
                raise ValueError("Swedish source chronology model differs")

    decisions = []
    candidate_ids = []
    selected_owners = dict(evidence.selected_owner_statuses)
    old_count_age_leads = 0
    sample_refusals: Counter[str] = Counter()
    for sample_id, source in sorted(accounting.indexes["samples"].items()):
        record = accounting.sample(source)
        sample = cast(dict[str, Any], record["source_sample"])
        country = str(sample["country_code"])
        sample_counts = by_sample[sample_id]
        country_counts = by_country[country]
        country_counts["samples"] += 1
        decision = sample_screen_decision(
            record,
            observation_counts=sample_counts,
            source_locator=source.locator(),
            source_owner_status=selected_owners.get(sample["dataset_id"]),
            require_source_owner=bool(evidence.owner_files),
        )
        count_lead = decision["count_candidate_observations"] > 0
        pollen_lead = decision["pollen_count_observations"] > 0
        age_lead = bool(decision["owned_comparable_age_claim_ids"])
        if count_lead:
            country_counts["samples_with_count_candidates"] += 1
        if age_lead:
            country_counts["samples_with_owned_comparable_age"] += 1
        if count_lead and age_lead:
            old_count_age_leads += 1
            country_counts["samples_with_count_and_comparable_age"] += 1
        if pollen_lead:
            country_counts["samples_with_pollen_count"] += 1
        reasons = cast(list[str], decision["reason_codes"])
        if reasons:
            country_counts["screen_refused_samples"] += 1
            for reason in reasons:
                sample_refusals[reason] += 1
                country_counts[f"reason_{reason}"] += 1
        else:
            candidate_ids.append(sample_id)
            country_counts["screen_candidate_samples"] += 1
        decisions.append(decision)

    available_samples = len(accounting.indexes["samples"])
    expected_observations = manifest["surfaces"]["observations"]["row_count"]
    if total_observations != expected_observations:
        raise ValueError("Observation screen does not cover the source denominator")
    if len(decisions) != available_samples:
        raise ValueError("Sample screen does not cover the source denominator")
    if sum(row["samples"] for row in by_country.values()) != available_samples:
        raise ValueError("Country sample screen does not reconcile")
    if sum(row["observations"] for row in by_country.values()) != total_observations:
        raise ValueError("Country observation screen does not reconcile")
    if sum(row["screen_candidate_samples"] for row in by_country.values()) != len(
        candidate_ids
    ):
        raise ValueError("Country candidate screen does not reconcile")
    if len(candidate_ids) > old_count_age_leads:
        raise ValueError("Pollen screen exceeds count/age prerequisite frontier")
    candidate_set = set(candidate_ids)
    if any(
        decision["sample_id"] in candidate_set
        and not (
            decision["count_candidate_observations"]
            and decision["owned_comparable_age_claim_ids"]
        )
        for decision in decisions
    ):
        raise ValueError("Pollen candidate lacks a count/age prerequisite")

    country_fields = (
        "samples",
        "observations",
        "count_candidate_observations",
        "refused_count_observations",
        "pollen_count_observations",
        "samples_with_count_candidates",
        "samples_with_owned_comparable_age",
        "samples_with_count_and_comparable_age",
        "samples_with_pollen_count",
        "screen_candidate_samples",
        "screen_refused_samples",
    )
    payload: dict[str, Any] = {
        "schema_version": "neotoma-pollen-prerequisite-screen.v1",
        "source_family": "neotoma",
        "source_snapshot_id": manifest["source_snapshot_id"],
        "normalized_build_id": manifest["build_id"],
        "raw_manifest_sha256": dict(evidence.raw_files)["manifest.json"],
        "normalized_manifest_sha256": hashlib.sha256(
            evidence.manifest_bytes
        ).hexdigest(),
        "source_denominators": {
            "available_samples": available_samples,
            "available_observations": total_observations,
            "source_age_claims": len(accounting.indexes["age_claims"]),
            "source_conflicts": len(accounting.indexes["conflicts"]),
            "source_orphans": len(accounting.indexes["orphans"]),
        },
        "screen_denominators": {
            "count_candidate_observations": sum(
                row["count_candidate_observations"] for row in by_country.values()
            ),
            "refused_count_observations": sum(
                row["refused_count_observations"] for row in by_country.values()
            ),
            "pollen_count_observations": sum(
                row["pollen_count_observations"] for row in by_country.values()
            ),
            "samples_with_count_and_comparable_age": old_count_age_leads,
            "necessary_candidate_samples": len(candidate_ids),
            "refused_samples": available_samples - len(candidate_ids),
            "count_candidate_source_label_statuses": dict(
                sorted(label_statuses.items())
            ),
            "count_refusal_reason_occurrences": dict(sorted(count_refusals.items())),
            "sample_refusal_reason_occurrences": dict(sorted(sample_refusals.items())),
        },
        "country_denominators": {
            country: {
                **{field: counts[field] for field in country_fields},
                "count_candidate_source_label_statuses": {
                    status: counts[f"count_label_{status}"]
                    for status in sorted(label_statuses)
                },
                "sample_refusal_reason_occurrences": {
                    reason: counts[f"reason_{reason}"]
                    for reason in sorted(sample_refusals)
                },
            }
            for country, counts in sorted(by_country.items())
        },
        "candidate_sample_ids": candidate_ids,
        "candidate_sample_ids_sha256": hashlib.sha256(
            canonical_bytes(candidate_ids)
        ).hexdigest(),
        "sample_decisions": decisions,
        "source_chronology_quality": {
            key: accounting.chronology_quality[key]
            for key in (
                "schema_version",
                "source_profile",
                "profiles",
                "source_denominators",
                "diagnostic_denominators",
                "claim_diagnostic_semantics",
            )
        },
        "screen_status": "prerequisite_only",
        "lra_accepted_samples": 0,
        "executable_request": None,
        "claims_not_made": [
            "reviewed_taxa_or_ppe",
            "selected_chronology",
            "compatible_pollen_denominator",
            "admitted_basin_geometry",
            "numerical_lra_input",
            "measured_vegetation_truth",
            "four_country_lra_admission",
        ],
    }
    if evidence.owner_files:
        payload["selected_source_owner_evidence"] = {
            "status": evidence.owner_evidence_status,
            "accepted_datasets": sum(
                status == "accepted" for status in selected_owners.values()
            ),
            "quarantined_datasets": sum(
                status != "accepted" for status in selected_owners.values()
            ),
            "claims_not_made": [
                "original_acquisition_custody",
                "source_rights",
                "scientific_admission",
            ],
        }
        if evidence.owner_evidence_status == "request_bound_receipt_reconciled":
            missing_datasets = set(selected_owners) - set(
                accounting.indexes["datasets"]
            )
            payload["selected_source_owner_evidence"].update(
                selected_datasets=(
                    None
                    if evidence.unresolved_inventory_occurrences
                    else len(selected_owners)
                ),
                identified_selected_datasets=len(selected_owners),
                unresolved_inventory_occurrences=evidence.unresolved_inventory_occurrences,
                datasets_without_materialized_source=len(missing_datasets),
                sample_denominator_scope="materialized_source_datasets_only",
            )
            if missing_datasets:
                payload["selected_source_owner_evidence"]["claims_not_made"].append(
                    "sample_counts_of_unmaterialized_datasets"
                )
            if evidence.unresolved_inventory_occurrences:
                payload["selected_source_owner_evidence"]["claims_not_made"].append(
                    "dataset_count_for_unresolved_inventory_occurrences"
                )
    else:
        payload["selected_source_owner_evidence"] = {
            "status": "legacy_unverified",
            "accepted_datasets": None,
            "quarantined_datasets": None,
            "claims_not_made": [
                "selected_source_owner_correspondence",
                "original_acquisition_custody",
                "source_rights",
                "scientific_admission",
            ],
        }
        payload["claims_not_made"].append("selected_source_owner_correspondence")
    evidence.assert_unchanged()
    content = canonical_bytes(payload)
    return NeotomaPollenScreen(content, hashlib.sha256(content).hexdigest())
