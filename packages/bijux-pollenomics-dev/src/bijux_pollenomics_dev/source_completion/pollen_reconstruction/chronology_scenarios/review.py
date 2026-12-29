"""Assemble source-owned chronology alternatives into a private review."""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    age_temporal_posture,
)

from ..observed_profiles.endpoints import source_window
from .assignments import ModelSupport, paired_site_bounds
from .comparisons import (
    Endpoint,
    IndicatorProfile,
    compare_alternatives,
    profile_direction,
)
from .decisions import source_decisions
from .endpoint_witnesses import endpoint_witnesses
from .source_controls import source_control_account
from .synthetic_mixing import physical_evidence_refusals, synthetic_control


def _catalogue_time_rule(
    counts: dict[str, Any], authority: dict[str, Any]
) -> dict[str, Any]:
    """Account for every assigned sample without selecting a source model."""
    rows = []
    for sample in sorted(counts["samples"], key=lambda row: row["sample_id"]):
        if sample["country_code"] != "SE":
            continue
        sid, dataset = sample["sample_id"], sample["dataset_id"]
        if dataset in authority["refusals"]:
            rows.append(
                {
                    "sample_id": sid,
                    "site_id": sample["site_id"],
                    "status": "source_use_refused",
                    "claim_ids": [],
                }
            )
            continue
        points = []
        for claim in authority["ages"][sid]:
            payload = claim["source_payload"]
            point = payload.get("age")
            if (
                age_temporal_posture(payload)["comparability_status"] == "comparable"
                and isinstance(point, (int, float))
                and not isinstance(point, bool)
            ):
                points.append((claim["chronology_claim_id"], 100 <= point < 7700))
        states = [inside for _, inside in points]
        status = (
            "no_comparable_point"
            if not states
            else "all_inside"
            if all(states)
            else "all_outside"
            if not any(states)
            else "mixed"
        )
        rows.append(
            {
                "sample_id": sid,
                "site_id": sample["site_id"],
                "status": status,
                "claim_ids": sorted(claim_id for claim_id, _ in points),
            }
        )
    sites = {row["site_id"] for row in rows}
    any_inside = [row for row in rows if row["status"] in {"all_inside", "mixed"}]
    return {
        "rule": "100 <= source_point_bp < 7700; any-comparable-source-point summary does not assert model identity or select an age model",
        "assigned_samples_before": len(rows),
        "assigned_sites_before": len(sites),
        "sample_partition": dict(
            sorted(Counter(row["status"] for row in rows).items())
        ),
        "samples_with_any_point_inside": len(any_inside),
        "sites_with_any_point_inside": len({row["site_id"] for row in any_inside}),
        "unknown_source_use_samples": sum(
            row["status"] == "source_use_refused" for row in rows
        ),
        "sample_rows": rows,
        "scope": "source_point_catalogue_sensitivity_not_calibration_or_scientific_admission",
    }


def source_point_endpoint_consensus(
    samples: list[dict[str, Any]], authority: dict[str, Any]
) -> dict[str, Any]:
    """Reproduce the distinct any-claim and all-claim historical site rules.

    These site-level evidence rules can join different models and samples;
    neither establishes a coherent model assignment or scientific chronology.
    """
    by_site: dict[str, dict[str, Any]] = {}
    seen: set[str] = set()
    for sample in sorted(samples, key=lambda row: row["sample_id"]):
        if sample["country_code"] != "SE":
            continue
        sid, site, dataset = (
            sample["sample_id"],
            sample["site_id"],
            sample["dataset_id"],
        )
        if sid in seen:
            raise ValueError("Source endpoint sample identity is repeated")
        seen.add(sid)
        site_row = by_site.setdefault(
            site,
            {
                "site_id": site,
                "younger_any": [],
                "older_any": [],
                "younger_all": [],
                "older_all": [],
                "source_use_refused_samples": [],
            },
        )
        if dataset in authority["refusals"]:
            site_row["source_use_refused_samples"].append(sid)
            continue
        slots: set[int | str] = set()
        claims_by_slot: dict[int, list[str]] = defaultdict(list)
        for claim in authority["ages"][sid]:
            payload = claim["source_payload"]
            if age_temporal_posture(payload)["comparability_status"] != "comparable":
                continue
            point = payload.get("age")
            if not isinstance(point, (int, float)) or isinstance(point, bool):
                slots.add("unresolved_point")
                continue
            source_slot = source_window(payload)
            slot: int | str = (
                source_slot if source_slot in (0, 1) else "outside_recent_endpoints"
            )
            slots.add(slot)
            if isinstance(slot, int):
                claims_by_slot[slot].append(claim["chronology_claim_id"])
        for slot, name in ((0, "younger"), (1, "older")):
            if slot not in slots:
                continue
            witness = {
                "sample_id": sid,
                "claim_ids": sorted(claims_by_slot[slot]),
                "other_point_slots": sorted(
                    str(value) for value in slots if value != slot
                ),
            }
            site_row[f"{name}_any"].append(witness)
            if slots == {slot}:
                site_row[f"{name}_all"].append(witness)
    rows = []
    for _site, row in sorted(by_site.items()):
        row["any_claim_paired"] = bool(row["younger_any"] and row["older_any"])
        row["all_claim_paired"] = bool(row["younger_all"] and row["older_all"])
        row["status"] = (
            "source_use_incomplete"
            if row["source_use_refused_samples"]
            else "authorized_source_point_frame"
        )
        rows.append(row)
    return {
        "site_rows": rows,
        "sites_with_any_claim_in_both_endpoints": sum(
            row["any_claim_paired"] for row in rows
        ),
        "sites_with_all_claims_in_both_endpoints": sum(
            row["all_claim_paired"] for row in rows
        ),
        "sites_with_source_use_refusals": sum(
            bool(row["source_use_refused_samples"]) for row in rows
        ),
        "scope": "historical_site_level_source_point_witness_rules_not_a_coherent_model_pair_or_scientific_admission",
    }


def _joint_cover_direction_outer_bound() -> dict[str, Any]:
    """Use no pollen-panel evidence to infer joint modeled cover directions."""
    signs = ("decrease", "unchanged", "increase")
    return {
        "allowed_direction_pairs": [
            {"open_land": ol, "cereal": cereal} for ol in signs for cereal in signs
        ],
        "excluded_direction_pairs": [],
        "domain": "two matched endpoints with 0 <= cereal cover <= open-land cover <= 1",
        "information": "unidentified_full_sign_set_no_data_derived_restriction",
        "attainability": "not_established_for_the_source_country_comparison",
        "probabilities": None,
        "scope": "modeled_cover_estimand_not_the_separate_literal_pollen_panel",
    }


def build_review(capture: dict[str, Any]) -> dict[str, Any]:
    """Summarize source scenarios without selecting or weighting chronologies.

    The capture must be produced by the owned authorized source transaction.
    Output comparisons concern an explicitly provisional reported-pollen panel;
    they are neither vegetation cover nor the modeled LandClim OL/AL quantity.
    """
    counts, authority = capture["counts"], capture["age_authority"]
    decisions = source_decisions(
        counts["samples"],
        authority["ages"],
        authority["model_inventory"],
        age_refusals=authority["refusals"],
        age_field_states=authority["age_field_states"],
    )
    samples = {row["sample_id"]: row for row in counts["samples"]}
    if len(samples) != len(counts["samples"]):
        raise ValueError("Registered sample identities are repeated")
    candidate_options: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in decisions["memberships"]:
        sample = samples[row["sample_id"]]
        if (
            sample["country_code"] == "SE"
            and sample["retained_screen_status"] == "necessary_candidate"
            and row["historical_point_slot"] is not None
        ):
            candidate_options[row["sample_id"]].append(row)
    switches = []
    for sample_id, sample_options in sorted(candidate_options.items()):
        if len(sample_options) < 2:
            continue
        sample_options.sort(key=lambda row: row["chronology_id"])
        for first, second in combinations(sample_options, 2):
            options = (first, second)
            values = [row["source_age_value"] for row in options]
            if any(
                not isinstance(value, (int, float)) or isinstance(value, bool)
                for value in values
            ):
                raise ValueError("Comparable source points require numeric values")
            domains = [100 <= value < 7700 for value in values]
            switches.append(
                {
                    "sample_id": sample_id,
                    "dataset_id": first["dataset_id"],
                    "site_id": first["site_id"],
                    "chronology_ids": [row["chronology_id"] for row in options],
                    "claim_ids": [row["chronology_claim_ids"] for row in options],
                    "source_age_values": values,
                    "historical_point_slots": [
                        row["historical_point_slot"] for row in options
                    ],
                    "different_slots": first["historical_point_slot"]
                    != second["historical_point_slot"],
                    "within_100_7700_bp": domains,
                    "crosses_catalogue_domain": domains[0] != domains[1],
                    "model_age_type_relations": [
                        row["model_age_type_relation"] for row in options
                    ],
                    "status": "conditional_unweighted_historical_source_points",
                }
            )
    windows: dict[tuple[str, str], dict[int, dict[str, Any]]] = defaultdict(dict)
    for row in capture["historical_endpoints"]["profile_windows"]:
        key = (row["dataset_id"], row["chronology_id"])
        ordinal = row["window"]
        if type(ordinal) is not int or ordinal in windows[key]:
            raise ValueError(
                "Historical profile window identity is invalid or repeated"
            )
        windows[key][ordinal] = row
    source_models = {
        (row["dataset_id"], row["chronology_id"]): row
        for row in decisions["decisions"]
        if row.get("chronology_id") is not None
    }
    if any(key not in source_models for key in windows):
        raise ValueError("Historical source profile lacks a native model owner")
    reported_defaults: dict[tuple[str, str], list[str]] = defaultdict(list)
    unresolved_default_type: list[str] = []
    for row in decisions["decisions"]:
        if row.get("source_default") is True:
            model_type = row.get("source_model_age_type")
            if not isinstance(model_type, str) or not model_type:
                unresolved_default_type.append(row["dataset_id"])
            else:
                reported_defaults[(row["dataset_id"], model_type)].append(
                    row["chronology_id"]
                )
    conflicting_defaults = [
        {
            "dataset_id": dataset,
            "source_model_age_type": kind,
            "chronology_ids": sorted(ids),
        }
        for (dataset, kind), ids in sorted(reported_defaults.items())
        if len(ids) > 1
    ]
    observations: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in counts["observations"]:
        sid = row["sample_id"]
        if sid not in samples or any(
            row[key] != samples[sid][key]
            for key in ("dataset_id", "site_id", "collection_unit_id", "country_code")
        ):
            raise ValueError("Observation has a foreign source owner")
        observations[sid].append(row)

    def endpoint(cell: dict[str, Any]) -> Endpoint:
        ids = tuple(sorted(cell["sample_ids"]))
        if not ids:
            return Endpoint((), None, None)
        numerator = cell["reported_direct_nisp"]
        denominator = 0
        for sid in ids:
            if sid not in samples:
                raise ValueError("Historical window has a foreign sample")
            eligible = [
                row
                for row in observations[sid]
                if row.get("native_pollen_status") == "literal_source_pollen"
                and row.get("source_unit") == "NISP"
            ]
            if not eligible or any(
                row.get("reader_count_status") != "count_candidate"
                or row.get("reader_typed_count") is None
                for row in eligible
            ):
                return Endpoint(ids, numerator, None)
            denominator += sum(int(row["reader_typed_count"]) for row in eligible)
        return Endpoint(ids, numerator, denominator)

    observed_support: dict[tuple[str, str], ModelSupport] = {}
    indicators: dict[str, list[IndicatorProfile]] = defaultdict(list)
    site_profiles: dict[str, list[bool]] = defaultdict(list)
    default_sites: set[str] = set()
    reference_sites: set[str] = set()
    refused_profiles: list[dict[str, Any]] = list(
        capture.get("historical_profile_refusals", [])
    )
    for (dataset, model), cells in sorted(windows.items()):
        if set(cells) != set(range(25)):
            raise ValueError(
                "A historical source model lacks its complete window frame"
            )
        older, younger = cells[1], cells[0]
        if older["dataset_id"] != dataset or younger["dataset_id"] != dataset:
            raise ValueError("Historical endpoints change source dataset")
        ids = older["sample_ids"] + younger["sample_ids"]
        sites = {samples[sid]["site_id"] for sid in ids}
        owner = source_models[(dataset, model)]
        site = owner["site_id"]
        if owner["status"] in {
            "duplicate_source_model_identifier",
            "ambiguous_source_model",
        }:
            refused_profiles.append(
                {
                    "dataset_id": dataset,
                    "chronology_id": model,
                    "reason": owner["status"],
                }
            )
            continue
        if sites and sites != {site}:
            raise ValueError("Historical endpoints change source site")
        paired = bool(older["sample_ids"] and younger["sample_ids"])
        observed_support[(dataset, model)] = ModelSupport(
            dataset,
            site,
            model,
            bool(older["sample_ids"]),
            bool(younger["sample_ids"]),
            owner["collection_unit_id"],
        )
        site_profiles[site].append(paired)
        if paired and owner.get("source_default") is True:
            default_sites.add(site)
        if paired and owner.get("selected_by_collection_unit_reference") is True:
            reference_sites.add(site)
        indicators[dataset].append(
            IndicatorProfile(
                dataset,
                site,
                model,
                "historical_unreviewed_cereal_lookup",
                "reported_literal_pollen_NISP_reader_candidates_not_original_terrestrial_sum",
                endpoint(older),
                endpoint(younger),
            )
        )
    # A native unit can contain several datasets. Include the complete native
    # model roster for each dataset and retain absent source profiles as unknown;
    # an unidentified model or inconsistent roster cannot become an assignment.
    country_by_dataset: dict[str, str] = {}
    for row in samples.values():
        dataset, country = row["dataset_id"], row["country_code"]
        if dataset in country_by_dataset and country_by_dataset[dataset] != country:
            raise ValueError("A source dataset has conflicting country assignments")
        country_by_dataset[dataset] = country
    per_unit: dict[str, dict[str, dict[str, ModelSupport]]] = defaultdict(
        lambda: defaultdict(dict)
    )
    excluded_units: dict[str, str] = {}
    for row in decisions["decisions"]:
        dataset, unit = row["dataset_id"], row["collection_unit_id"]
        if country_by_dataset.get(dataset) != "SE":
            continue
        model = row.get("chronology_id")
        if model is None or row["status"] in {
            "duplicate_source_model_identifier",
            "ambiguous_source_model",
        }:
            excluded_units[unit] = "unidentified_or_ambiguous_native_model"
            continue
        per_unit[unit][dataset][model] = observed_support.get(
            (dataset, model),
            ModelSupport(dataset, row["site_id"], model, None, None, unit),
        )
    for unit, datasets in per_unit.items():
        rosters = [set(models) for models in datasets.values()]
        if any(roster != rosters[0] for roster in rosters[1:]):
            excluded_units[unit] = "inconsistent_native_unit_model_rosters"
    support = [
        option
        for unit, datasets in per_unit.items()
        if unit not in excluded_units
        for models in datasets.values()
        for option in models.values()
    ]
    bounds = paired_site_bounds(support) if support else None
    if bounds is not None:
        bounds["scope"] += (
            ";identified_reconciled_native_units_only_excluded_units_not_bounded"
        )
    site_by_unit: dict[str, set[str]] = defaultdict(set)
    for sample in samples.values():
        if sample["country_code"] == "SE":
            site_by_unit[sample["collection_unit_id"]].add(sample["site_id"])
    if any(len(sites) != 1 for sites in site_by_unit.values()):
        raise ValueError("A native collection unit has conflicting site assignments")
    excluded_sites = {next(iter(site_by_unit[unit])) for unit in excluded_units}
    possible_included_sites = {
        row.site_id for row in support if row.paired is not False
    }
    population_bounds = {
        "lower_paired_source_sites": bounds["minimum_paired_source_sites"]
        if bounds is not None
        else 0,
        "upper_paired_source_sites": len(possible_included_sites | excluded_sites),
        "excluded_native_units": len(excluded_units),
        "excluded_source_sites": len(excluded_sites),
        "attainability": "not_established_for_excluded_units_or_unknown_physical_aliases",
        "scope": "outer_bound_for_registered_assigned_source_sites_not_independent_basins_or_scientific_admission",
    }
    profiles = [
        profile_direction(p)
        for dataset in sorted(indicators)
        for p in indicators[dataset]
    ]
    alternatives = [
        compare_alternatives(a, b)
        for dataset in sorted(indicators)
        for a, b in combinations(indicators[dataset], 2)
    ]
    return {
        **decisions,
        "age_switches": switches,
        "indicator_profiles": profiles,
        "site_alternatives": alternatives,
        "paired_bounds": bounds,
        "catalogue_time_rule": _catalogue_time_rule(counts, authority),
        "source_point_endpoint_consensus": source_point_endpoint_consensus(
            counts["samples"], authority
        ),
        "joint_cover_direction_outer_bound": _joint_cover_direction_outer_bound(),
        "assigned_source_site_outer_bounds": population_bounds,
        "refused_historical_profiles": refused_profiles,
        "excluded_native_units": [
            {"collection_unit_id": unit, "reason": reason}
            for unit, reason in sorted(excluded_units.items())
        ],
        "conflicting_default_flags": conflicting_defaults,
        "unresolved_default_type_datasets": sorted(set(unresolved_default_type)),
        "historical_endpoints": capture["historical_endpoints"],
        "summary": {
            "candidate_samples_with_two_source_point_models": sum(
                len(options) == 2 for options in candidate_options.values()
            ),
            "candidate_samples_with_alternative_source_point_models": sum(
                len(options) >= 2 for options in candidate_options.values()
            ),
            "candidate_samples_changing_historical_slot": len(
                {row["sample_id"] for row in switches if row["different_slots"]}
            ),
            "candidate_samples_crossing_catalogue_domain": len(
                {
                    row["sample_id"]
                    for row in switches
                    if row["crosses_catalogue_domain"]
                }
            ),
            "sites_with_any_paired_source_profile": sum(
                any(values) for values in site_profiles.values()
            ),
            "sites_with_every_eligible_historical_point_profile_paired": sum(
                all(values) for values in site_profiles.values()
            ),
            "sites_with_paired_source_default_flag": len(default_sites),
            "sites_with_paired_collection_unit_reference": len(reference_sites),
            "collection_unit_reference_scope": "authorized_reference_subset_not_approved_chronology_selection_or_complete_historical_baseline",
            "reference_use_refused_datasets": len(
                {
                    row["dataset_id"]
                    for row in decisions["decisions"]
                    if row.get("collection_unit_reference_status")
                    == "reference_use_refused"
                }
            ),
            "source_default_flag_scope": "unadjudicated_source_flags_not_scientific_default_selection",
            "conflicting_same_type_default_groups": len(conflicting_defaults),
            "datasets_with_unknown_default_age_type": len(set(unresolved_default_type)),
            "conditional_indicator_comparison_statuses": dict(
                sorted(Counter(row["status"] for row in alternatives).items())
            ),
        },
        "source_control_account": source_control_account(authority["model_inventory"]),
        "endpoint_support_witnesses": endpoint_witnesses(
            decisions["decisions"],
            decisions["memberships"],
            counts["samples"],
            profiles,
        ),
        "synthetic_mixing_control": synthetic_control(),
        "physical_mixing_refusals": physical_evidence_refusals(counts["samples"]),
        "source_use_purpose": capture["source_use_purpose"],
        "open_land_direction_status": "unavailable_without_compatible_reconstruction_and_qualified_indicator_definition",
        "scope": "private_conditional_unweighted_source_point_review_not_vegetation_cover_or_LRA_admission",
    }
