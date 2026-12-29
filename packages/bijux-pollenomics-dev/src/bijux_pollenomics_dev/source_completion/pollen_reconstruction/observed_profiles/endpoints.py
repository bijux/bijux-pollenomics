"""Bind historical lookup witnesses to exact native sample/model endpoints."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping
import json
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    age_temporal_posture,
    finite_number,
)

from .historical_policy import DIRECT_LABELS
from .chronology_claims import prequalify_historical_profiles

EDGES = (
    0,
    100,
    350,
    700,
    1200,
    1700,
    2200,
    2700,
    3200,
    3700,
    4200,
    4700,
    5200,
    5700,
    6200,
    6700,
    7200,
    7700,
    8200,
    8700,
    9200,
    9700,
    10200,
    10700,
    11200,
    11700,
)


def source_window(age: Mapping[str, Any]) -> int | None:
    """Use only the historical nonnegative calendar source-point convention."""
    posture = age_temporal_posture(age)
    if (
        age.get("agetype")
        not in {"Calendar years BP", "Calibrated radiocarbon years BP"}
        or posture["comparability_status"] != "comparable"
    ):
        return None
    value = finite_number(age.get("age"))
    if value is None:
        return None
    return next(
        (
            i
            for i, (lower, upper) in enumerate(zip(EDGES[:-1], EDGES[1:], strict=True))
            if lower <= value < upper
        ),
        None,
    )


def review_endpoints(
    counts: dict[str, Any],
    occurrences: list[dict[str, Any]],
    source_ages: Mapping[str, list[dict[str, Any]]],
    age_refusals: Mapping[str, str],
) -> dict[str, Any]:
    """Retain all source models without selecting, pooling or admitting one.

    `source_ages` must come from the current guarded native-age transaction.
    A serialized witness table or count receipt alone cannot grant this use.
    """
    samples = {row["sample_id"]: row for row in counts["samples"]}
    if len(samples) != len(counts["samples"]):
        raise ValueError("Historical sample identity is repeated")
    native_horizons = {}
    for sid, sample in samples.items():
        support = sample.get("source_sample_support")
        fields = json.loads(support) if isinstance(support, str) else {}
        field = fields.get("analysisunitid", {})
        value = field.get("value")
        native_horizons[sid] = (
            f"{sample['collection_unit_id']}/native-analysis-unit:{value}"
            if field.get("present") is True and type(value) is int and value > 0
            else None
        )
    by_sample: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in occurrences:
        owner = samples.get(row["sample_id"])
        if owner is None or any(
            row[key] != owner[key]
            for key in ("dataset_id", "collection_unit_id", "site_id", "country_code")
        ):
            raise ValueError("Historical occurrence differs from its native owner")
        by_sample[row["sample_id"]].append(row)
    bins: dict[tuple[str, str, int], list[str]] = defaultdict(list)
    source_profiles: set[tuple[str, str]] = set()
    age_rows = []
    window_witnesses = []
    if any(sid not in samples for sid in source_ages):
        raise ValueError("Historical source age lacks its registered sample")
    original_ages = source_ages
    source_ages, profile_refusals = prequalify_historical_profiles(
        list(samples.values()), source_ages, require_subject_type=False
    )
    withheld = {
        sid
        for sid, claims in original_ages.items()
        if len(source_ages[sid]) < len(claims)
    }
    for sid, sample in samples.items():
        ages = source_ages.get(sid)
        if not ages:
            age_rows.append(
                {
                    **{
                        key: sample[key]
                        for key in (
                            "sample_id",
                            "dataset_id",
                            "site_id",
                            "collection_unit_id",
                            "country_code",
                        )
                    },
                    "chronology_id": None,
                    "chronology_claim_id": None,
                    "source_age": None,
                    "native_age_ordinal": None,
                    "window": None,
                    "status": "source_age_withheld_ambiguous_model_profile"
                    if sid in withheld
                    else "source_age_unreported"
                    if ages == []
                    else "source_age_use_refused_or_roster_unavailable",
                }
            )
            continue
        seen_models: set[int] = set()
        for ordinal, claim in enumerate(ages):
            age = claim.get("source_payload")
            if (
                not isinstance(age, dict)
                or claim.get("subject_id") != sid
                or not isinstance(claim.get("chronology_claim_id"), str)
                or any(
                    claim.get(key) != sample[key]
                    for key in (
                        "dataset_id",
                        "collection_unit_id",
                        "site_id",
                        "country_code",
                    )
                )
            ):
                raise ValueError(
                    "Historical age claim differs from its native sample owner"
                )
            model = age.get("chronologyid")
            if type(model) is not int or model <= 0:
                age_rows.append(
                    {
                        "sample_id": sid,
                        "native_age_ordinal": ordinal,
                        "status": "unresolved_native_chronology_identity",
                        "source_age": age,
                    }
                )
                continue
            window = source_window(age)
            eligible = (
                age.get("agetype")
                in {"Calendar years BP", "Calibrated radiocarbon years BP"}
                and age_temporal_posture(age)["comparability_status"] == "comparable"
            )

            model_id = (
                sample["collection_unit_id"].replace("collection-unit:", "chronology:")
                + f":{model}"
            )
            if window is not None and model in seen_models:
                raise ValueError(
                    "Multiple usable source claims for the same sample/model"
                )
            if window is not None:
                seen_models.add(model)
            if eligible and sample["country_code"] == "SE":
                source_profiles.add((sample["dataset_id"], model_id))
            if claim.get("chronology_id") != model_id:
                raise ValueError(
                    "Historical claim model differs from its native reference"
                )
            age_row = {
                **{
                    key: sample[key]
                    for key in (
                        "sample_id",
                        "dataset_id",
                        "site_id",
                        "collection_unit_id",
                        "country_code",
                    )
                },
                "chronology_id": model_id,
                "native_age_ordinal": ordinal,
                "chronology_claim_id": claim["chronology_claim_id"],
                "source_relation_path": claim.get("source_relation_path"),
                "source_locator": claim.get("_source_locator"),
                "source_age": age,
                "window": window,
                "status": "historical_source_point"
                if window is not None
                else "unavailable_or_outside_source_point_window",
            }
            age_rows.append(age_row)
            if window is None or sample["country_code"] != "SE":
                continue
            bins[(sample["dataset_id"], model_id, window)].append(sid)
            direct_rows = [
                row
                for row in by_sample[sid]
                if row["historical_lookup"] in DIRECT_LABELS
                and row["historical_count"] is not None
            ]
            if not direct_rows:
                window_witnesses.append(
                    {
                        **age_row,
                        "observation_id": None,
                        "historical_lookup": None,
                        "historical_count": None,
                        "native_count_locator": None,
                        "positive": False,
                        "positive_direct_witness": False,
                        "historical_status": "no_reported_direct_channel_unknown_not_zero",
                        "denominator_admission": "not_admitted",
                    }
                )
            for row in by_sample[sid]:
                window_witnesses.append(
                    {
                        **row,
                        **age_row,
                        "native_count_locator": row["native_source_locator"],
                        "positive": row["historical_count"] is not None
                        and row["historical_count"] > 0,
                        "positive_direct_witness": row["historical_lookup"]
                        in DIRECT_LABELS
                        and row["historical_count"] is not None
                        and row["historical_count"] > 0,
                    }
                )
    profiles = []
    pairs = []
    for dataset, model in sorted(source_profiles):
        profile = []
        for window in range(25):
            roster = bins[(dataset, model, window)]
            if len(roster) != len(set(roster)):
                raise ValueError("Historical window sample roster is repeated")
            direct = [
                row
                for sid in roster
                for row in by_sample[sid]
                if row["historical_lookup"] in DIRECT_LABELS
                and row["historical_count"] is not None
            ]
            positive = [row for row in direct if row["historical_count"] > 0]
            rye = {
                row["sample_id"]
                for row in positive
                if row["historical_lookup"] == "Secale"
            }
            other = {
                row["sample_id"]
                for row in positive
                if row["historical_lookup"] == "Cerealia-t"
            }
            rye_horizons = {
                value for sid in rye if (value := native_horizons[sid]) is not None
            }
            other_horizons = {
                value for sid in other if (value := native_horizons[sid]) is not None
            }
            cell = {
                "dataset_id": dataset,
                "chronology_id": model,
                "window": window,
                "lower_inclusive_bp": EDGES[window],
                "upper_exclusive_bp": EDGES[window + 1],
                "sample_ids": sorted(roster),
                "sample_count": len(roster),
                "positive_sample_ids": sorted(rye | other),
                "direct_observation_ids": [row["observation_id"] for row in direct],
                "positive_observation_ids": [row["observation_id"] for row in positive],
                "explicit_zero_observation_ids": [
                    row["observation_id"]
                    for row in direct
                    if row["historical_count"] == 0
                ],
                "observable_samples": len({row["sample_id"] for row in direct}),
                "source_rye_lookup_sample_ids": sorted(rye),
                "source_other_lookup_sample_ids": sorted(other),
                "same_sample_codetection_ids": sorted(rye & other),
                "different_sample_codetection_within_window": bool(
                    rye and other and not rye & other
                ),
                "same_native_analysis_unit_keys": sorted(rye_horizons & other_horizons),
                "native_analysis_unit_missing_for_positive_samples": sorted(
                    sid for sid in rye | other if native_horizons[sid] is None
                ),
                "horizon_interpretation": "native_analysis_unit_ownership_not_physical_core_equivalence",
                "physical_horizon_status": "not_inferred_from_shared_window_or_depth",
                "direct_row_sum_nisp": sum(row["historical_count"] for row in direct),
                "reported_direct_nisp": sum(row["historical_count"] for row in direct)
                if direct
                else None,
                "detection_state": "reported_positive_historical_lookup"
                if positive
                else "zero_only_in_present_channels_remaining_taxa_unreported"
                if direct
                else "no_reported_direct_channel_unknown_not_zero"
                if roster
                else "no_dated_samples_under_historical_source_rule",
                "denominator_status": "not_original_terrestrial_sum",
                "taxon_policy_status": "historical_unreviewed_source_lookup",
            }
            profile.append(cell)
            profiles.append(cell)
        if not profile[0]["sample_ids"] or not profile[1]["sample_ids"]:
            continue
        younger, older = profile[0], profile[1]
        y, o = bool(younger["positive_sample_ids"]), bool(older["positive_sample_ids"])
        site_ids = {
            samples[sid]["site_id"]
            for sid in younger["sample_ids"] + older["sample_ids"]
        }
        if len(site_ids) != 1:
            raise ValueError("Historical pair changes native site owner")
        pairs.append(
            {
                "site_id": next(iter(site_ids)),
                "dataset_id": dataset,
                "chronology_id": model,
                "pattern": "both"
                if y and o
                else "older_only"
                if o
                else "younger_only"
                if y
                else "neither",
                "younger": younger,
                "older": older,
                "single_younger_positive_sample": len(younger["positive_sample_ids"])
                == 1,
                "minimum_sample_disputes_to_remove_younger": len(
                    younger["positive_sample_ids"]
                )
                if y
                else None,
                "minimum_sample_disputes_to_remove_older": len(
                    older["positive_sample_ids"]
                )
                if o
                else None,
                "minimum_occurrence_record_disputes_to_remove_younger": len(
                    younger["positive_observation_ids"]
                )
                if y
                else None,
                "minimum_occurrence_record_disputes_to_remove_older": len(
                    older["positive_observation_ids"]
                )
                if o
                else None,
                "physical_horizon_and_lab_removal_status": "unresolved_native_ids_do_not_establish_independent_horizons_or_labs",
                "shared_dataset_model_dispute": "one_conditional_source_policy_dispute_removes_this_profile_not_evidence_of_false_grains",
            }
        )
    site_rows = []
    for site in sorted({row["site_id"] for row in samples.values()}):
        site_samples = [row for row in samples.values() if row["site_id"] == site]
        site_pairs = [row for row in pairs if row["site_id"] == site]
        patterns = {row["pattern"] for row in site_pairs}
        refused = {
            row["dataset_id"]: age_refusals[row["dataset_id"]]
            for row in site_samples
            if row["dataset_id"] in age_refusals
        }
        status = (
            "unresolved_source_use"
            if refused
            else next(iter(patterns))
            if len(patterns) == 1
            else "unresolved_between_source_models"
            if patterns
            else "unresolved_no_same_profile_endpoint_pair"
        )
        site_rows.append(
            {
                "site_id": site,
                "pattern": status,
                "profile_pair_count": len(site_pairs),
                "pair_ids": [
                    [row["dataset_id"], row["chronology_id"]] for row in site_pairs
                ],
                "age_refusals": refused,
                "source_models_selected": False,
                "younger_witness_union": sorted(
                    {
                        sid
                        for pair in site_pairs
                        if pair["pattern"] == "both"
                        for sid in pair["younger"]["positive_sample_ids"]
                    }
                ),
                "single_younger_profile_ids": [
                    [pair["dataset_id"], pair["chronology_id"]]
                    for pair in site_pairs
                    if pair["pattern"] == "both"
                    and pair["single_younger_positive_sample"]
                ],
            }
        )
    direct_screen = [
        row
        for row in occurrences
        if row["country_code"] == "SE"
        and samples[row["sample_id"]]["retained_screen_status"] == "necessary_candidate"
        and row["historical_lookup"] in DIRECT_LABELS
        and row["historical_count"] is not None
    ]
    return {
        "model_profile_refusals": profile_refusals,
        "occurrences": occurrences,
        "source_age_rows": age_rows,
        "window_witnesses": window_witnesses,
        "profile_windows": profiles,
        "pairs": pairs,
        "sites": site_rows,
        "counts": {
            "direct_se_screen_occurrences": len(direct_screen),
            "registered_direct_occurrences": sum(
                row["historical_lookup"] in DIRECT_LABELS for row in occurrences
            ),
            "direct_and_unmatched_occurrences": len(occurrences),
            "paired_source_profiles": len(pairs),
            "paired_source_sites": len({row["site_id"] for row in pairs}),
            "sites_with_one_distinct_younger_witness_across_profiles": sum(
                len(site["younger_witness_union"]) == 1 for site in site_rows
            ),
            "site_patterns": dict(
                Counter(
                    row["pattern"] for row in site_rows if row["profile_pair_count"]
                )
            ),
            "sites_with_a_paired_profile_having_single_younger_witness": len(
                {
                    row["site_id"]
                    for row in pairs
                    if row["pattern"] == "both"
                    and row["single_younger_positive_sample"]
                }
            ),
        },
        "scope": "historical_unreviewed_lookup_and_source_point_windows_no_taxonomy_chronology_denominator_or_scientific_admission",
    }
