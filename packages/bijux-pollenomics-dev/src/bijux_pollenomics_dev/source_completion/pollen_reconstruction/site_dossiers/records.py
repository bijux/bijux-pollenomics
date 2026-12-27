"""Reconcile site dossiers to the complete registered native owner frame."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]

from ...swedish_register.coverage import coverage


def build_dossiers(
    table: pa.Table,
    profile: dict[str, Any],
    historical: dict[str, Any],
    age_access: dict[str, Any],
    comparison_profiles: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Preserve every registered parent and source-qualified child disposition."""
    account = coverage(table)
    rows = table.to_pylist()
    by_kind: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_kind[row["entity_kind"]].append(row)
    registered = {row["sample_id"]: row for row in by_kind["sample"]}
    samples = {row["sample_id"]: row for row in profile["samples"]}
    if len(samples) != len(profile["samples"]) or samples.keys() != registered.keys():
        raise ValueError("Dossier sample roster differs from the validated register")
    owners = ("site_id", "dataset_id", "collection_unit_id", "country_code")
    if any(
        any(sample[key] != registered[sid][key] for key in owners)
        for sid, sample in samples.items()
    ):
        raise ValueError("Dossier sample owner differs from the validated register")
    sites = {row["site_id"]: row for row in profile["sites"]}
    if len(sites) != len(profile["sites"]) or not set(sites) <= {
        r["site_id"] for r in by_kind["site"]
    }:
        raise ValueError("Dossier profile sites differ from the validated register")
    witnesses: dict[str, list[dict[str, Any]]] = defaultdict(list)
    age_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in historical["source_age_rows"]:
        owner = samples.get(row["sample_id"])
        if owner is None or any(row[key] != owner[key] for key in owners):
            raise ValueError("Dossier age claim differs from its sample owner")
        if (
            owner["dataset_id"] in age_access["refusals"]
            and row.get("source_age") is not None
        ):
            raise ValueError("Refused chronology cannot supply an age value")
        age_rows[row["site_id"]].append(row)
    for row in historical["window_witnesses"]:
        owner = samples.get(row["sample_id"])
        if owner is None or any(row[key] != owner[key] for key in owners):
            raise ValueError("Dossier endpoint witness differs from its sample owner")
        witnesses[row["site_id"]].append(
            {
                key: row.get(key)
                for key in (
                    "sample_id",
                    "dataset_id",
                    "collection_unit_id",
                    "chronology_id",
                    "chronology_claim_id",
                    "window",
                    "historical_status",
                    "observation_id",
                    "historical_lookup",
                    "historical_count",
                    "positive_direct_witness",
                )
            }
        )
    source_sites = {row["site_id"]: row for row in historical["sites"]}
    result = []
    for site in sorted(by_kind["site"], key=lambda item: item["source_site_id"]):
        identity = site["site_id"]
        if identity != f"neotoma:site:{site['source_site_id']}":
            raise ValueError("Dossier site route is not a canonical native identity")
        site_units = [
            row for row in by_kind["collection_unit"] if row["site_id"] == identity
        ]
        site_datasets = [
            row for row in by_kind["dataset"] if row["site_id"] == identity
        ]
        timeline = []
        for dataset in sorted(site_datasets, key=lambda item: item["dataset_id"]):
            members = [
                samples[row["sample_id"]]
                for row in by_kind["sample"]
                if row["dataset_id"] == dataset["dataset_id"]
            ]
            source_statuses = sorted({row["source_use_status"] for row in members})
            if len(source_statuses) > 1:
                raise ValueError("Dataset samples have inconsistent count authority")
            allowed = source_statuses == ["permitted"]
            age_allowed = dataset["dataset_id"] in age_access["authorities"]
            age_refusal = age_access["refusals"].get(dataset["dataset_id"])
            if age_allowed and age_refusal is not None:
                raise ValueError("Chronology authority is both granted and refused")
            screen = Counter(
                registered[row["sample_id"]]["screen_status"] for row in members
            )
            timeline.append(
                {
                    "dataset_id": dataset["dataset_id"],
                    "collection_unit_id": dataset["collection_unit_id"],
                    "source_owner_disposition": dataset["source_owner_disposition"],
                    "registered_samples": len(members),
                    "count_source_status": source_statuses[0]
                    if source_statuses
                    else "unavailable_no_registered_samples",
                    "count_candidate_samples": sum(
                        row["reader_count_candidate_rows"] > 0 for row in members
                    )
                    if allowed
                    else None,
                    "count_only_samples": sum(
                        row["reader_count_candidate_rows"] > 0
                        and not registered[row["sample_id"]][
                            "owned_comparable_age_claim_ids"
                        ]
                        for row in members
                    )
                    if allowed and age_allowed
                    else None,
                    "age_screened_samples": sum(
                        bool(
                            registered[row["sample_id"]][
                                "owned_comparable_age_claim_ids"
                            ]
                        )
                        for row in members
                    )
                    if age_allowed
                    else None,
                    "chronology_source_status": "permitted"
                    if age_allowed
                    else ("refused" if age_refusal is not None else "unavailable"),
                    "chronology_source_reason": age_refusal,
                    "historical_screen_candidates": screen.get("necessary_candidate", 0)
                    if allowed
                    else None,
                    "historical_screen_excluded": screen.get("refused", 0)
                    if allowed
                    else None,
                    "comparison_eligible_samples": None,
                    "comparison_eligibility": "unavailable_no_approved_chronology_taxonomy_or_comparison_decision",
                    "next_evidence": [
                        "source-specific chronology selection",
                        "approved taxon and denominator",
                        "qualified comparison support",
                    ],
                }
            )
        contexts = []
        dataset_ids = {row["dataset_id"] for row in site_datasets}
        for row in comparison_profiles:
            dataset_id = f"neotoma:dataset:{row['native_dataset_id']}"
            if dataset_id not in dataset_ids:
                continue
            if row["native_site_id"] != site["source_site_id"]:
                raise ValueError("Published model context has a foreign site owner")
            owner = next(
                item for item in site_datasets if item["dataset_id"] == dataset_id
            )
            if (
                owner["collection_unit_id"]
                != f"neotoma:collection-unit:{row['native_collection_unit_id']}"
            ):
                raise ValueError("Published model context has a foreign unit owner")
            contexts.append(
                {
                    "dataset_id": dataset_id,
                    "collection_unit_id": f"neotoma:collection-unit:{row['native_collection_unit_id']}",
                    "chronology_id": row["native_chronology_id"],
                    "declared_grid_ids": row["declared_grid_ids"],
                    "candidate_radius_associations": row[
                        "all_matching_workbook_radius_associations"
                    ],
                    "original_geometry_candidates": row[
                        "all_original_geometry_protocol_candidates"
                    ],
                    "scope": "published_conditional_source_profile_not_independent_validation",
                }
            )
        site_profile = sites.get(identity)
        result.append(
            {
                "schema_version": "swedish-site-dossier.v1",
                "site_id": identity,
                "native_site_id": site["source_site_id"],
                "name": site["source_name"],
                "country_code": site["country_code"],
                "country_status": site["country_decision_status"],
                "country_reason": site["country_ambiguity_reason"],
                "physical_identity": "unresolved_source_site_not_independent_basin",
                "collection_unit_ids": sorted(
                    row["collection_unit_id"] for row in site_units
                ),
                "dataset_timeline": timeline,
                "registered_samples": sum(
                    row["registered_samples"] for row in timeline
                ),
                "observed_profile": site_profile,
                "historical_endpoint": source_sites.get(identity),
                "source_age_claims": age_rows[identity],
                "historical_source_witnesses": witnesses[identity],
                "published_model_contexts": contexts,
                "cross_scale": {
                    "distance": None,
                    "overlap": None,
                    "period": None,
                    "ancestry": "unresolved",
                    "eligibility": "unavailable_no_source_matched_comparison",
                    "subtraction": "refused_incomparable_definitions",
                },
                "scope": "private_source_account_not_chronology_selection_or_independent_validation",
            }
        )
    if len(result) != account["totals"]["site"]:
        raise ValueError("Dossier routes do not cover the register")
    return result
