"""Account for the source frame before any temporal-pooling admission."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.endpoints import (
    EDGES,
    source_window,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    TEMPORAL_POOLING,
)


def inventory_unassessed_windows(
    counts: dict[str, Any], ages: dict[str, Any]
) -> dict[str, Any]:
    """Inventory supplied Swedish source owners without assuming model eligibility.

    This inventory is not an eligibility decision for every possible model. It
    records that this call supplies no approved comparison request, chronology,
    common count denominator, or regional input.
    """
    source_use = counts["source_use"]
    if source_use["purpose"] != TEMPORAL_POOLING:
        raise ValueError("Temporal pooling requires its own source-use assessment")
    granted = set(source_use["permitted"])
    blocked = set(source_use["blocked"])
    if granted & blocked:
        raise ValueError("Count authority has conflicting dispositions")
    age_granted = set(ages["authorities"])
    age_blocked = set(ages["refusals"])
    if age_granted & age_blocked:
        raise ValueError("Chronology authority conflicts with source dispositions")
    if any(
        authority["purpose"] != TEMPORAL_POOLING
        for authority in ages["authorities"].values()
    ):
        raise ValueError("Chronology authority has a different purpose")
    constraints = {row["dataset_id"]: row for row in counts["denominator_constraints"]}
    if len(constraints) != len(counts["denominator_constraints"]):
        raise ValueError("Dataset denominator constraint is duplicated")
    samples = counts["samples"]
    ids = [row["sample_id"] for row in samples]
    if len(ids) != len(set(ids)):
        raise ValueError("Source sample roster contains duplicate identities")
    by_site: dict[str, list[dict[str, Any]]] = defaultdict(list)
    point_samples: dict[tuple[str, int], set[str]] = defaultdict(set)
    point_models: dict[tuple[str, int], set[tuple[str, str, str]]] = defaultdict(set)
    points_without_model: dict[tuple[str, int], set[str]] = defaultdict(set)
    point_occurrences: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    seen_claims: set[str] = set()
    by_id: dict[str, dict[str, Any]] = {}
    unassigned = 0
    for sample in samples:
        if sample["dataset_id"] not in granted | blocked:
            raise ValueError("Sample dataset is absent from count dispositions")
        constraint = constraints.get(sample["dataset_id"])
        if constraint is None or any(
            constraint[key] != sample[key]
            for key in ("site_id", "collection_unit_id", "country_code")
        ):
            raise ValueError("Dataset denominator constraint has a different owner")
        if sample["dataset_id"] not in age_granted | age_blocked:
            raise ValueError("Sample dataset is absent from chronology dispositions")
        sid = sample["sample_id"]
        by_id[sid] = sample
        if sample["dataset_id"] in age_granted:
            if sid not in ages["ages"]:
                raise ValueError("Authorized sample has no age-field disposition")
            for claim in ages["ages"][sid]:
                if claim.get("subject_id") != sid or any(
                    claim.get(key) != sample[key]
                    for key in ("site_id", "dataset_id", "collection_unit_id")
                ):
                    raise ValueError("Source age claim differs from its sample owner")
                identity = claim.get("chronology_claim_id")
                if (
                    not isinstance(identity, str)
                    or not identity
                    or identity in seen_claims
                ):
                    raise ValueError(
                        "Source age claim occurrence identity is invalid or duplicated"
                    )
                seen_claims.add(identity)
                payload = claim.get("source_payload")
                if not isinstance(payload, dict):
                    raise ValueError("Source age claim has no native payload")
                index = (
                    source_window(payload) if payload.get("age") is not None else None
                )
                if sample["country_code"] == "SE" and index is not None:
                    key = (sample["site_id"], index)
                    point_samples[key].add(sid)
                    model = claim.get("chronology_id")
                    point_occurrences[key].append(
                        {
                            "sample_id": sid,
                            "dataset_id": sample["dataset_id"],
                            "collection_unit_id": sample["collection_unit_id"],
                            "chronology_id": model,
                            "chronology_claim_id": identity,
                            "source_age_type": payload.get("agetype"),
                            "source_point_year_bp": str(payload["age"]),
                        }
                    )
                    if isinstance(model, str) and model:
                        point_models[key].add(
                            (sample["dataset_id"], sample["collection_unit_id"], model)
                        )
                    else:
                        points_without_model[key].add(sid)
        if sample["country_code"] == "SE":
            by_site[sample["site_id"]].append(sample)
        else:
            unassigned += 1
    rows = []
    for site, site_samples in sorted(by_site.items()):
        for index, (lower, upper) in enumerate(zip(EDGES[:-1], EDGES[1:], strict=True)):
            source_ids = sorted(point_samples[(site, index)])
            source_rows = [by_id[sid] for sid in source_ids]
            rows.append(
                {
                    "site_id": site,
                    "window_lower_cal_bp": lower,
                    "window_upper_cal_bp": upper,
                    "registered_site_samples": len(site_samples),
                    "conditional_source_point_samples": len(source_ids),
                    "conditional_source_point_sample_ids": source_ids,
                    "conditional_source_point_model_owners": sorted(
                        point_models[(site, index)]
                    ),
                    "conditional_source_point_occurrences": sorted(
                        point_occurrences[(site, index)],
                        key=lambda row: row["chronology_claim_id"],
                    ),
                    "source_point_samples_with_unbound_model": sorted(
                        points_without_model[(site, index)]
                    ),
                    "source_point_denominator_dispositions": dict(
                        sorted(
                            Counter(
                                str(
                                    row.get(
                                        "terrestrial_denominator_status", "not_supplied"
                                    )
                                )
                                for row in source_rows
                            ).items()
                        )
                    ),
                    "source_point_pooling_dispositions": dict(
                        sorted(
                            Counter(
                                str(row.get("pooling_status", "not_supplied"))
                                for row in source_rows
                            ).items()
                        )
                    ),
                    "status": "not_assessed_no_qualified_comparison_request",
                    "not_supplied_to_this_call": [
                        "selected_chronology",
                        "compatible_pooled_counts",
                        "qualified_denominator",
                        "regional_input",
                        "shared_love_parameters",
                    ],
                    "site_dataset_denominator_constraints": {
                        dataset: {
                            key: constraints[dataset].get(key, "not_supplied")
                            for key in (
                                "terrestrial_sum_status",
                                "denominator_admission",
                                "metadata_use_status",
                            )
                        }
                        for dataset in sorted(
                            {row["dataset_id"] for row in site_samples}
                        )
                    },
                    "count_authority_refused_datasets": sorted(
                        {
                            row["dataset_id"]
                            for row in site_samples
                            if row["dataset_id"] in blocked
                        }
                    ),
                    "chronology_authority_refused_datasets": sorted(
                        {
                            row["dataset_id"]
                            for row in site_samples
                            if row["dataset_id"] in age_blocked
                        }
                    ),
                    "numeric_result": None,
                }
            )
    return {
        "source_snapshot_id": counts["source_snapshot_id"],
        "source_use_purpose": source_use["purpose"],
        "registered_sweden_samples": sum(map(len, by_site.values())),
        "other_or_unassigned_samples": unassigned,
        "sweden_sites": len(by_site),
        "count_authorities": len(granted),
        "count_refusals": len(blocked),
        "chronology_authorities": len(ages["authorities"]),
        "chronology_refusals": len(ages["refusals"]),
        "windows": rows,
    }
