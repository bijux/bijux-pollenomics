"""Relate authorized dating-control occurrences to retained profile contrasts."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from typing import Any


def profile_consequences(
    graph: Mapping[str, Any], retained: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Describe reported support without selecting a model or proving independence.

    The caller must use the graph from its current authorized source transaction
    and separately bind the retained report to its source identity.
    """
    controls = {row["control_occurrence"]: row for row in graph["controls"]}
    if len(controls) != len(graph["controls"]):
        raise ValueError("Repeated native control occurrence")
    by_model: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for link in graph["assay_links"]:
        for occurrence in link["control_occurrences"]:
            if occurrence not in controls:
                raise ValueError("Assay link lacks its source occurrence")
            by_model[controls[occurrence]["model_occurrence"]].append(link)
    pair_windows: dict[tuple[int, int, int, int], list[dict[str, Any]]] = defaultdict(
        list
    )
    window_keys = set()
    for row in retained["window_rows"]:
        key = (
            row["native_dataset_id"],
            row["native_collection_unit_id"],
            row["reference_chronology_id"],
            row["alternative_chronology_id"],
        )
        if any(type(identity) is not int or identity <= 0 for identity in key):
            raise ValueError("Retained profile owner is not a positive native ID")
        window = row["window_index"]
        if type(window) is not int or window < 0 or (*key, window) in window_keys:
            raise ValueError("Retained profile window identity is invalid or repeated")
        window_keys.add((*key, window))
        pair_windows[key].append(row)
    result = []
    seen = set()
    for model in graph["models"]:
        key = model["model_occurrence"]
        if key in seen:
            raise ValueError("Repeated native model occurrence")
        seen.add(key)
        matching = []
        if model["model_identity_status"] == "reported":
            for (dataset, unit, first, second), rows in pair_windows.items():
                if (
                    dataset == model["dataset_id"]
                    and unit == model["collection_unit_id"]
                    and model["native_model_id"]
                    in (
                        first,
                        second,
                    )
                ):
                    matching.append(
                        {
                            "reference_model_id": first,
                            "alternative_model_id": second,
                            "windows": [
                                {
                                    name: row[name]
                                    for name in (
                                        "window_index",
                                        "younger_cal_bp",
                                        "older_cal_bp_exclusive",
                                        "status",
                                        "reference_samples",
                                        "alternative_samples",
                                        "shared_sample_count",
                                    )
                                }
                                for row in rows
                            ],
                        }
                    )
        links = by_model.get(key, [])
        result.append(
            {
                "dataset_id": model["dataset_id"],
                "site_id": model["site_id"],
                "collection_unit_id": model["collection_unit_id"],
                "model_occurrence": key,
                "native_model_id": model["native_model_id"],
                "model_identity_status": model["model_identity_status"],
                "source_control_status": model["control_field_status"],
                "shared_assay_ids": sorted(
                    {
                        x["native_assay_id"]
                        for x in links
                        if x["status"] == "shared_native_assay_identifier"
                    }
                ),
                "unresolved_assay_ids": sorted(
                    {
                        x["native_assay_id"]
                        for x in links
                        if x["status"] == "unresolved_source_identity"
                    }
                ),
                "retained_profile_support": matching,
                "retained_profile_status": "reported_conditional"
                if matching
                else "unavailable",
                "independent_confirmation": "not_established",
                "uncertainty_consequence": "not_quantified_shared_controls_do_not_establish_independence",
            }
        )
    return result
