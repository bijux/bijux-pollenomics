"""Describe conditional identification sensitivity on exact source-model witnesses."""

from __future__ import annotations

from typing import Any


def endpoint_sensitivity(
    inventory: dict[str, Any], endpoints: dict[str, Any]
) -> dict[str, Any]:
    """Vary an explicitly single direct source record without imputing an absence.

    The caller must build both inputs in the same fresh count and chronology
    source-use transaction. No chronology is selected, and the hypothetical
    unresolved identification does not establish a false historical grain.
    """
    leads = {
        row["observation_id"]: row for row in inventory["single_grain_source_leads"]
    }
    if len(leads) != len(inventory["single_grain_source_leads"]):
        raise ValueError("Single-grain source occurrence is repeated")
    witnesses: dict[tuple[str, str, int, str], dict[str, Any]] = {}
    for row in endpoints["window_witnesses"]:
        obs = row.get("observation_id")
        if obs not in leads or row.get("positive_direct_witness") is not True:
            continue
        key = (row["dataset_id"], row["chronology_id"], row["window"], obs)
        if key in witnesses:
            raise ValueError("Source-model observation witness is repeated")
        source = leads[obs]
        if (
            any(
                row.get(field) != source[field]
                for field in (
                    "dataset_id",
                    "site_id",
                    "collection_unit_id",
                    "sample_id",
                    "country_code",
                )
            )
            or type(row.get("historical_count")) is not int
            or row.get("historical_count") != 1
            or row.get("historical_lookup") != source["historical_lookup"]
            or not isinstance(row.get("chronology_claim_id"), str)
            or not row["chronology_claim_id"]
        ):
            raise ValueError("Source-model witness differs from its count or age owner")
        witnesses[key] = row
    results = []
    for pair in endpoints["pairs"]:
        for label in ("younger", "older"):
            window = pair[label]
            positives = window["positive_observation_ids"]
            if len(positives) != len(set(positives)):
                raise ValueError("Profile window repeats a positive observation")
            if len(positives) != 1 or positives[0] not in leads:
                continue
            key = (
                pair["dataset_id"],
                pair["chronology_id"],
                window["window"],
                positives[0],
            )
            row = witnesses.get(key)
            if (
                row is None
                or row["site_id"] != pair["site_id"]
                or row["sample_id"] not in window["sample_ids"]
            ):
                raise ValueError(
                    "Single-record endpoint lacks its exact source-model witness"
                )
            results.append(
                {
                    "site_id": pair["site_id"],
                    "dataset_id": pair["dataset_id"],
                    "collection_unit_id": row["collection_unit_id"],
                    "chronology_id": pair["chronology_id"],
                    "chronology_claim_id": row["chronology_claim_id"],
                    "sample_id": row["sample_id"],
                    "observation_id": row["observation_id"],
                    "window": window["window"],
                    "endpoint": label,
                    "source_lookup": row["historical_lookup"],
                    "reported_direct_source_count": 1,
                    "source_label_scenario": "one_reported_direct_positive_source_record",
                    "unresolved_identification_scenario": "no_remaining_positive_direct_source_record_in_this_window",
                    "preservation_scenario": "withheld_unestablished_source_specific_preservation",
                    "interpretation": "conditional_source_witness_not_ecological_absence_or_proof_of_error",
                }
            )
    paired_keys = {
        (pair["dataset_id"], pair["chronology_id"], pair[label]["window"], observation)
        for pair in endpoints["pairs"]
        for label in ("younger", "older")
        for observation in pair[label]["positive_observation_ids"]
    }
    sensitivity_ids = {row["observation_id"] for row in results}
    lead_dispositions = []
    for observation_id, source in sorted(leads.items()):
        matches = [row for key, row in witnesses.items() if key[3] == observation_id]
        paired = any(
            (row["dataset_id"], row["chronology_id"], row["window"], observation_id)
            in paired_keys
            for row in matches
        )
        if source["historical_lookup"] == "unmatched":
            status = "unmapped_lookup_not_a_direct_endpoint"
        elif observation_id in sensitivity_ids:
            status = "single_record_endpoint_sensitivity"
        elif paired:
            status = "paired_endpoint_has_additional_direct_records"
        elif matches:
            status = "no_paired_endpoint_for_source_model_window"
        else:
            status = "no_eligible_source_model_window_witness"
        lead_dispositions.append(
            {
                "observation_id": observation_id,
                "sample_id": source["sample_id"],
                "dataset_id": source["dataset_id"],
                "site_id": source["site_id"],
                "source_lookup": source["historical_lookup"],
                "source_model_window_witnesses": len(matches),
                "endpoint_disposition": status,
                "scope": "source_witness_only_not_ecological_absence_or_chronology_selection",
            }
        )
    return {
        "schema_version": "swedish-cereal-laboratory-endpoint-sensitivity.v1",
        "witnesses": results,
        "lead_dispositions": lead_dispositions,
        "scope": "private_historical_lookup_same_dataset_model_source_point_no_chronology_selection_or_vegetation_admission",
    }
