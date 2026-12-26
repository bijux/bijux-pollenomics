"""Describe source overlaps and enforce conservative independent-pool boundaries."""

from __future__ import annotations

from collections import defaultdict
import itertools
import json
import math
from typing import Any

from .records import DatasetRecords, source_depth_units


def depth_unit_status(first: DatasetRecords, second: DatasetRecords) -> str:
    """Expose explicit unit conflicts without assigning a missing unit or offset."""
    units = set()
    missing = False
    for record in (first, second):
        for sample in record.samples.values():
            try:
                declarations = source_depth_units(sample)
            except ValueError:
                return "invalid_source_depth_unit"
            if not declarations:
                missing = True
            units.update(declarations)
    if len(units) > 1:
        return "conflicting_source_depth_units"
    if not units:
        return "source_depth_unit_not_recorded"
    return (
        "partially_recorded_source_depth_unit"
        if missing
        else "same_explicit_source_depth_unit"
    )


def compare_pair(first: DatasetRecords, second: DatasetRecords) -> dict[str, Any]:
    """Compare reported horizons without identifying physical samples or cores."""
    if first.dataset["site_id"] != second.dataset["site_id"]:
        raise ValueError("Repeat dataset comparison requires one source site")
    if first.dataset["dataset_id"] == second.dataset["dataset_id"]:
        raise ValueError("Repeat dataset comparison requires distinct datasets")
    first_depths, second_depths = first.depths(), second.depths()
    shared = sorted(first_depths.keys() & second_depths.keys())
    same_unit = (
        first.dataset["collection_unit_id"] == second.dataset["collection_unit_id"]
    )
    unit_status = depth_unit_status(first, second)
    count_permitted = all(
        record.dataset.get("count_use_status") != "blocked"
        for record in (first, second)
    )
    ages_permitted = all(
        record.dataset.get("chronology_use_status") != "blocked"
        for record in (first, second)
    )
    horizons = []
    for depth in shared:
        left, right = first_depths[depth], second_depths[depth]
        unique = len(left) == len(right) == 1
        pollen_equal = None
        measurements_equal = None
        ages_equal = None
        if unique and count_permitted:
            left_pollen = first.vector(left[0], pollen_only=True)
            right_pollen = second.vector(right[0], pollen_only=True)
            if left_pollen and right_pollen:
                pollen_equal = left_pollen == right_pollen
            left_measurements = first.vector(left[0], pollen_only=False)
            right_measurements = second.vector(right[0], pollen_only=False)
            if left_measurements and right_measurements:
                measurements_equal = left_measurements == right_measurements
        if unique and ages_permitted:
            left_ages = first.age_claims(left[0])
            right_ages = second.age_claims(right[0])
            if left_ages and right_ages:
                ages_equal = left_ages == right_ages
        horizons.append(
            {
                "reported_depth": depth,
                "first_sample_ids": left,
                "second_sample_ids": right,
                "sample_correspondence": "one_per_dataset" if unique else "ambiguous",
                "literal_pollen_vectors_equal": pollen_equal,
                "literal_measurement_vectors_equal": measurements_equal,
                "literal_age_claims_equal": ages_equal,
                "physical_horizon_identity": "not_established",
            }
        )
    matches = (
        sum(row["literal_pollen_vectors_equal"] is True for row in horizons)
        if any(row["literal_pollen_vectors_equal"] is not None for row in horizons)
        else None
    )
    total_samples = len(first.samples) + len(second.samples)
    complete_parallel = (
        same_unit
        and all(
            record.dataset.get("depth_profile_status")
            not in {"explicit_unit_contradiction", "invalid_source_depth_unit"}
            for record in (first, second)
        )
        and unit_status
        not in {"conflicting_source_depth_units", "invalid_source_depth_unit"}
        and bool(shared)
        and len(shared) == len(first.samples) == len(second.samples)
        and matches == len(shared)
    )
    return {
        "site_id": first.dataset["site_id"],
        "first_dataset_id": first.dataset["dataset_id"],
        "second_dataset_id": second.dataset["dataset_id"],
        "first_collection_unit_id": first.dataset["collection_unit_id"],
        "second_collection_unit_id": second.dataset["collection_unit_id"],
        "same_source_collection_unit": same_unit,
        "first_samples": len(first.samples),
        "second_samples": len(second.samples),
        "retained_sample_ids": total_samples,
        "shared_reported_depths": len(shared),
        "matching_pollen_vectors_at_shared_depth": matches,
        "count_vector_comparison_status": "permitted"
        if count_permitted
        else "source_use_blocked",
        "age_claim_comparison_status": "permitted"
        if ages_permitted
        else "source_use_blocked",
        "decision": "parallel_measurements_single_representation_per_pool"
        if complete_parallel
        else "distinct_units_keep_separate"
        if not same_unit
        else "unresolved_overlap_keep_separate",
        "joint_pool_status": "blocked_without_physical_independence_decision",
        "physical_core_identity": "not_established",
        "depth_unit_comparison": unit_status,
        "depth_profile_status": {
            record.dataset["dataset_id"]: record.dataset.get(
                "depth_profile_status", "not_supplied"
            )
            for record in (first, second)
        },
        "depth_axis_comparability": "same_collection_unit_source_labels_only"
        if same_unit
        else "offset_and_common_axis_not_established",
        "source_methods": {
            record.dataset["dataset_id"]: {
                "dataset_metadata": {
                    name: record.dataset.get("source_payload", {}).get(name)
                    for name in ("datasettype", "database", "datasetnotes")
                },
                "collection_unit_metadata": {
                    name: record.dataset.get("collection_unit_metadata", {}).get(name)
                    for name in (
                        "collectiondevice",
                        "collunittype",
                        "collectionunit",
                        "handle",
                        "notes",
                        "colldate",
                    )
                },
                "collection_unit_metadata_status": record.dataset.get(
                    "collection_unit_metadata_status", "source_fields_supplied"
                ),
                "collection_unit_metadata_presence": record.dataset.get(
                    "collection_unit_metadata_presence"
                ),
                "preparation_aliquot_transcription_status": "not_established_by_method_metadata",
            }
            for record in (first, second)
        },
        "horizons": horizons,
        "source_profiles": {
            record.dataset["dataset_id"]: [
                {"reported_depth": depth, "sample_ids": identities}
                for depth, identities in record.depths().items()
            ]
            for record in (first, second)
        },
    }


def compare_sites(records: dict[str, DatasetRecords]) -> list[dict[str, Any]]:
    """Keep each source site's dataset pairs and unresolved decisions explicit."""
    by_site: dict[str, list[DatasetRecords]] = defaultdict(list)
    for key in sorted(records):
        by_site[records[key].dataset["site_id"]].append(records[key])
    return [
        compare_pair(first, second)
        for site in sorted(by_site)
        for first, second in itertools.combinations(by_site[site], 2)
    ]


def check_source_pool(
    selected_datasets: list[str], records: dict[str, DatasetRecords]
) -> int:
    """Count selected source rows once; this boundary never admits an LRA input."""
    if len(set(selected_datasets)) != len(selected_datasets) or any(
        key not in records for key in selected_datasets
    ):
        raise ValueError("Pool dataset selection is missing or repeats")
    selected = {key: records[key] for key in selected_datasets}
    if compare_sites(selected):
        raise ValueError(
            "Joint pooling requires a source-qualified independence decision"
        )
    return sum(len(record.samples) for record in selected.values())


def matching_vector_leads(records: dict[str, DatasetRecords]) -> list[dict[str, Any]]:
    """Find literal matches within and across profiles, without deduplicating them."""
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for key, record in sorted(records.items()):
        for identity, sample in sorted(record.samples.items()):
            vector = record.vector(identity, pollen_only=True)
            if not vector:
                continue
            signature = json.dumps(sorted(vector.items()), ensure_ascii=False)
            groups[signature].append(
                {
                    "site_id": record.dataset["site_id"],
                    "collection_unit_id": record.dataset["collection_unit_id"],
                    "dataset_id": key,
                    "sample_id": identity,
                    "source_depth": sample.get("source_depth"),
                    "source_analysis_unit_id": sample.get("source_analysis_unit_id"),
                    "source_sample_name": sample.get("source_sample_name"),
                }
            )
    return [
        {
            "status": "review_lead_not_proof_of_duplication",
            "preparation_and_transcription_identity": "not_established",
            "members": members,
        }
        for _, members in sorted(groups.items())
        if len(members) > 1
    ]


def literal_window_samples(
    record: DatasetRecords, chronology_id: str, younger: float, older: float
) -> list[str]:
    """Audit half-open native calibrated point labels, not a selected chronology."""
    if not math.isfinite(younger) or not math.isfinite(older) or younger >= older:
        raise ValueError("Finite ordered source age audit boundaries required")
    return sorted(
        identity
        for identity, claims in record.ages.items()
        if any(
            claim.get("chronology_id") == chronology_id
            and claim.get("source_age_type") == "Calibrated radiocarbon years BP"
            and type(claim.get("source_age_value")) in (int, float)
            and younger <= claim["source_age_value"] < older
            for claim in claims
        )
    )
