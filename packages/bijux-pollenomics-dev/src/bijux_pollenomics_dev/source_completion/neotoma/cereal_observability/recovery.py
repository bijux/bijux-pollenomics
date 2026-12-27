"""Bound an accessible original-source recovery without ordering unknown leads."""

from __future__ import annotations

from typing import Any

from .reporting import endpoint_state


def assess_recovery(
    inventory: dict[str, Any], windows: dict[str, Any], original: dict[str, Any]
) -> dict[str, Any]:
    """Compare the declared literal two-window reporting decision by model.

    Source correspondence and age inputs require independent qualification.
    This projection grants no source use or calendar-model admission.
    """
    rows = {
        row["sample_id"]: row
        for row in inventory["rows"]
        if row["native_taxon_id"] == 3926
        and row["dataset_id"] == "neotoma:dataset:19913"
    }
    matched = {row["sample_id"]: row for row in original["rows"]}
    if set(rows) != set(matched) or not rows or len(matched) != len(original["rows"]):
        raise ValueError(
            "Recovery comparison requires the complete matched source roster"
        )
    models = sorted(
        {
            row["chronology_id"]
            for row in windows["profile_windows"]
            if row["chronology_id"] is not None
        }
    )
    comparisons = []
    for model in models:
        pair = []
        for endpoint in (0, 1):
            matches = [
                row
                for row in windows["profile_windows"]
                if row["chronology_id"] == model and row["window"] == endpoint
            ]
            if len(matches) != 1:
                raise ValueError("Recovery model omits or repeats a declared endpoint")
            window = matches[0]
            identities = window["sample_ids"]
            if len(set(identities)) != len(identities) or any(
                sid not in rows for sid in identities
            ):
                raise ValueError("Recovery endpoint changes matched sample ownership")
            cells = [rows[sid] for sid in identities]
            pair.append(
                {
                    "window": endpoint,
                    "lower_inclusive_bp": window["lower_inclusive_bp"],
                    "upper_exclusive_bp": window["upper_exclusive_bp"],
                    "sample_ids": identities,
                    "native_decision": endpoint_state(
                        [row["native_status"] for row in cells]
                    ),
                    "recovered_decision": endpoint_state(
                        [row["reporting_status"] for row in cells]
                    ),
                    "resolved_recorded_zero_sample_states": sum(
                        row["native_status"] == "unreported"
                        and row["reporting_status"] == "recorded_zero"
                        for row in cells
                    ),
                }
            )
        before = all(row["native_decision"] == "reported_detection" for row in pair)
        after = all(row["recovered_decision"] == "reported_detection" for row in pair)
        resolved = all(
            row["recovered_decision"]
            in {"reported_detection", "recorded_nondetection_panel"}
            for row in pair
        )
        gain = int(after) - int(before) if resolved else None
        comparisons.append(
            {
                "chronology_id": model,
                "endpoints": pair,
                "binary_paired_reporting_detection_gain_best": gain,
                "binary_paired_reporting_detection_gain_worst": gain,
                "ranking_status": "qualified_conditional_singleton_bound"
                if gain is not None
                else "incomparable_endpoint_reporting_unresolved",
            }
        )
    return {
        "endpoint_policy": {
            "windows": [0, 1],
            "intervals_cal_bp_half_open": [[0, 100], [100, 350]],
            "decision": "literal source3926 reporting detection in both windows",
            "models": "every independently authorized native model; no selected scientific chronology",
        },
        "qualified_candidate": {
            "source": "doi:10.1594/PANGAEA.738429",
            "dataset_id": "neotoma:dataset:19913",
            "access": "actual original table independently captured and locally assessed",
            "conditions": "attribution; CC-BY-NC-3.0; named local noncommercial review; private exports only",
            "cost": None,
            "cost_status": "not_established_not_zero",
            "source_relation": "maintained107depth527anchor_and4reportedSecale_cells; physical_core_identity_not_established",
            "models": comparisons,
        },
        "other_source_protocol_candidates": {
            "status": "incomparable_requestability_endpoint_links_and_admissible_impact_not_established",
            "cost": None,
            "access": None,
            "ties": "not_assessed_unknown_does_not_establish_equal_impact",
            "scope": "Other cited study or DOI leads are not proven unavailable or requestable; no complete ordering, frame-wide zero gain or absence of recoverable protocols is claimed.",
        },
    }
