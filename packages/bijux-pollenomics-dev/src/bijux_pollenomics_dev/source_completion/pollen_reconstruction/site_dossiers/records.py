"""Reconcile site dossiers to the complete registered native owner frame."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]

from ...swedish_register.coverage import coverage


def _cross_scale() -> dict[str, Any]:
    return {
        "site_to_grid_distance": None,
        "spatial_overlap": None,
        "matched_period": None,
        "data_ancestry": "unresolved",
        "eligibility": "unavailable_no_source_matched_comparison",
        "subtraction": "refused_missing_comparability_evidence",
    }


def build_dossiers(
    table: pa.Table,
    profile: dict[str, Any],
    historical: dict[str, Any],
    age_access: dict[str, Any],
    comparison_profiles: list[dict[str, Any]],
    lineage_sites: list[dict[str, Any]] | None = None,
    atlas_features: list[dict[str, Any]] | None = None,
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
    if (
        len(sites) != len(profile["sites"])
        or not {row["site_id"] for row in samples.values()} <= set(sites)
        or not set(sites) <= {r["site_id"] for r in by_kind["site"]}
    ):
        raise ValueError("Dossier profile sites differ from the validated register")
    witnesses: dict[str, list[dict[str, Any]]] = defaultdict(list)
    age_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in historical["source_age_rows"]:
        owner = samples.get(row["sample_id"])
        if owner is None or any(
            key in row and row[key] != owner[key] for key in owners
        ):
            raise ValueError("Dossier age claim differs from its sample owner")
        if (
            any(key not in row for key in owners)
            and row.get("status") != "unresolved_native_chronology_identity"
        ):
            raise ValueError("Dossier age claim lacks its source owner")
        if (
            owner["dataset_id"] in age_access["refusals"]
            and row.get("source_age") is not None
        ):
            raise ValueError("Refused chronology cannot supply an age value")
        age_rows[owner["site_id"]].append(
            {**row, **{key: owner[key] for key in owners}}
        )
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
    context_ids = [row["source_profile_key"] for row in comparison_profiles]
    if any(not isinstance(key, str) or not key for key in context_ids) or len(
        set(context_ids)
    ) != len(context_ids):
        raise ValueError("Published source profile identity is missing or repeated")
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
                    "count_source_reasons": sorted(
                        {
                            str(row["source_use_reason"])
                            for row in members
                            if row.get("source_use_reason") is not None
                        }
                    ),
                    "count_candidate_samples": sum(
                        row["reader_count_candidate_rows"] > 0 for row in members
                    )
                    if allowed
                    else None,
                    "retained_screen_count_only_samples": sum(
                        row["reader_count_candidate_rows"] > 0
                        and not registered[row["sample_id"]][
                            "owned_comparable_age_claim_ids"
                        ]
                        for row in members
                    )
                    if allowed and age_allowed
                    else None,
                    "retained_screen_age_claim_samples": sum(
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
                    "screen_basis": "historical_register_screen_not_current_chronology_selection",
                    "historical_screen_candidates": screen.get("necessary_candidate", 0)
                    if allowed
                    else None,
                    "historical_screen_excluded": screen.get("refused", 0)
                    if allowed
                    else None,
                    "retained_screen_reason_counts": dict(
                        sorted(
                            Counter(
                                reason
                                for row in members
                                for reason in registered[row["sample_id"]][
                                    "reason_codes"
                                ]
                            ).items()
                        )
                    )
                    if allowed and age_allowed
                    else None,
                    "comparison_eligible_samples": None,
                    "comparison_eligibility": "unavailable_no_approved_chronology_taxonomy_or_comparison_decision",
                    "next_evidence": [
                        "count-use authority"
                        if not allowed
                        else "source-specific chronology selection",
                        "chronology-use authority"
                        if not age_allowed
                        else "chronology and age selection review",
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
                    "source_profile_key": row["source_profile_key"],
                    "chronology_id": row["native_chronology_id"],
                    "declared_grid_ids": row["declared_grid_ids"],
                    "literal_panel": row["literal_panel"],
                    "static_radius_m": row["static_radius_m"],
                    "candidate_radius_associations": row[
                        "all_matching_workbook_radius_associations"
                    ],
                    "original_geometry_candidates": row[
                        "all_original_geometry_protocol_candidates"
                    ],
                    "scope": "published_conditional_source_profile_not_independent_validation",
                    "cross_scale": _cross_scale(),
                }
            )
        site_profile = sites.get(identity)
        names = site_profile.get("source_site_names", []) if site_profile else []
        site_count_statuses = {
            item["count_source_status"]
            for item in timeline
            if item["registered_samples"] > 0
        }
        if not site_count_statuses:
            observation_status = "unavailable_no_registered_samples"
        elif "blocked" in site_count_statuses and "permitted" in site_count_statuses:
            observation_status = "partly_available_source_use_refused_for_some_datasets"
        elif "blocked" in site_count_statuses:
            observation_status = "source_use_refused"
        else:
            observation_status = (site_profile or {}).get(
                "depth_panel_status", "unavailable_profile_status"
            )
        outcomes = [
            {
                "role": "observation",
                "status": observation_status,
                "support_samples": sum(item["registered_samples"] for item in timeline),
                "link": "observed.svg" if site_profile is not None else None,
                "next_action": "resolve source-use or depth support where unavailable",
            },
            *(
                {
                    "role": role,
                    "status": "pending_analysis",
                    "support_samples": None,
                    "link": None,
                    "next_action": "qualify chronology, taxonomy, spatial support and source use before analysis",
                }
                for role in ("regional", "local", "change")
            ),
        ]
        atlas_candidates = []
        for feature in atlas_features or []:
            feature_id = feature["id"]
            properties = feature["properties"]
            native_matches = [
                row
                for row in site_datasets
                if feature_id
                == ":".join(
                    (
                        "neotoma",
                        str(site["source_site_id"]),
                        row["collection_unit_id"].rsplit(":", 1)[1],
                        row["dataset_id"].rsplit(":", 1)[1],
                    )
                )
            ]
            name_match = any(
                name.casefold() == str(properties.get("name", "")).casefold()
                for name in names
            )
            if not native_matches and not name_match:
                continue
            atlas_candidates.append(
                {
                    "source_record_id": feature_id,
                    "source_name": properties.get("name"),
                    "source_grid_label": properties.get("source_grid_label"),
                    "source_window_count": properties.get("source_window_count"),
                    "identity_status": "exact_native_owner_chain"
                    if native_matches
                    else "name_only_candidate_identity_unresolved",
                    "cross_provider_link": properties.get(
                        "cross_provider_link", "unresolved"
                    ),
                    "coordinates": "not_copied_view_separately_published_source_atlas",
                    "cross_scale": _cross_scale(),
                }
            )
        lineage = []
        for row in lineage_sites or []:
            if row["neotoma_site_id"] != site["source_site_id"]:
                continue
            if f"neotoma:dataset:{row['neotoma_dataset_id']}" not in dataset_ids:
                raise ValueError("Published lineage has a foreign dataset owner")
            lineage.append(
                {
                    "dataset_id": f"neotoma:dataset:{row['neotoma_dataset_id']}",
                    "landclim_record_id": row["landclim_record_id"],
                    "landclim_grid_record_id": row["landclim_grid_record_id"],
                    "source_record_coordinate_distance_km": row[
                        "coordinate_distance_km"
                    ],
                    "conclusion": row["conclusion"],
                    "distance_scope": "between_metadata_site_records_not_site_to_grid_center",
                }
            )
        result.append(
            {
                "schema_version": "swedish-site-dossier.v1",
                "site_id": identity,
                "native_site_id": site["source_site_id"],
                "name": names[0] if names else None,
                "source_aliases": names,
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
                "published_source_lineage": lineage,
                "published_atlas_candidates": atlas_candidates,
                "planned_products": outcomes,
                "cross_scale": _cross_scale(),
                "scope": "private_source_account_not_chronology_selection_or_independent_validation",
            }
        )
    if len(result) != account["totals"]["site"]:
        raise ValueError("Dossier routes do not cover the register")
    return result
