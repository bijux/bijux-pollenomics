"""Conserve reporting slots in separate conditional source-model partitions."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from ...pollen_reconstruction.observed_profiles.endpoints import EDGES
from .reporting import STATUSES


def status_counts(rows: list[dict[str, Any]], field: str) -> dict[str, int]:
    """Count source query slots, not grains or scientifically identified cereals."""
    counts = Counter(row[field] for row in rows)
    if set(counts) - STATUSES:
        raise ValueError("Unrecognized reporting status")
    return {status: counts[status] for status in sorted(STATUSES)}


def summarize(inventory: dict[str, Any], review: dict[str, Any]) -> dict[str, Any]:
    """Keep unassessed windows unavailable and conserve unassigned query slots.

    Each source model is an alternative partition. Its counts must not be
    summed across models as though they were independent samples or sites.
    """
    sites: dict[str, list[dict[str, Any]]] = defaultdict(list)
    samples = {row["sample_id"]: row for row in inventory["samples"]}
    rows = inventory["rows"]
    if len(samples) != len(inventory["samples"]) or len(
        {r["row_id"] for r in rows}
    ) != len(rows):
        raise ValueError("Reporting roster repeats a sample or slot")
    for row in rows:
        if (
            row["sample_id"] not in samples
            or row["site_id"] != samples[row["sample_id"]]["site_id"]
        ):
            raise ValueError("Reporting slot changes owner")
        sites[row["site_id"]].append(row)
    declared = len(inventory["vocabulary"])
    population = Counter(r["sample_id"] for r in rows)
    if len(rows) != len(samples) * declared or any(
        population[sid] != declared for sid in samples
    ):
        raise ValueError("Reporting slots do not conserve samples and concepts")
    by_model: dict[tuple[str, str], dict[str, int | None]] = defaultdict(dict)
    for age in review.get("source_age_rows", []):
        sid = age["sample_id"]
        if sid not in samples:
            raise ValueError("Conditional source age is not registered")
        owner_keys = ("site_id", "dataset_id", "collection_unit_id")
        present = [key in age for key in owner_keys]
        if any(present) and (
            not all(present) or any(age[key] != samples[sid][key] for key in owner_keys)
        ):
            raise ValueError("Conditional source age changes its registered owner")
        model = age.get("chronology_id")
        if model is None:
            if (
                not all(present)
                and age.get("status") != "unresolved_native_chronology_identity"
            ):
                raise ValueError(
                    "Source age without an owner is not a recognized unresolved occurrence"
                )
            continue
        if not all(present):
            raise ValueError("Identified source model has no registered owner")
        window = age["window"]
        if window is not None and (
            type(window) is not int or not 0 <= window < len(EDGES) - 1
        ):
            raise ValueError("Conditional window is outside the declared partition")
        memberships = by_model[(age["site_id"], model)]
        if sid in memberships and memberships[sid] != window:
            raise ValueError("One source model gives conflicting point windows")
        memberships[sid] = window
    site_totals: list[dict[str, Any]] = []
    windows: list[dict[str, Any]] = []
    for site, cells in sorted(sites.items()):
        sample_ids = {row["sample_id"] for row in cells}
        site_totals.append(
            {
                "site_id": site,
                "sample_count": len(sample_ids),
                "query_slots": len(cells),
                "native": status_counts(cells, "native_status"),
                "source_augmented": status_counts(cells, "reporting_status"),
            }
        )
        models: list[tuple[str | None, dict[str, int | None]]] = [
            (model, mapping)
            for (owner, model), mapping in sorted(by_model.items())
            if owner == site
        ]
        for model, mapping in models or [(None, {})]:
            assigned = {sid for sid, window in mapping.items() if window is not None}
            for number, (lower, upper) in enumerate(
                zip(EDGES[:-1], EDGES[1:], strict=True)
            ):
                selected = [
                    row for row in cells if mapping.get(row["sample_id"]) == number
                ]
                windows.append(
                    {
                        "site_id": site,
                        "chronology_id": model,
                        "window": number,
                        "lower_inclusive_bp": lower,
                        "upper_exclusive_bp": upper,
                        "sample_count": len({r["sample_id"] for r in selected})
                        if model
                        else None,
                        "query_slots": len(selected) if model else None,
                        "native": status_counts(selected, "native_status")
                        if model
                        else None,
                        "source_augmented": status_counts(selected, "reporting_status")
                        if model
                        else None,
                        "status": "conditional_source_point_window"
                        if selected
                        else "unavailable_no_dated_samples"
                        if model
                        else "unavailable_source_age_use_not_assessed",
                    }
                )
            unassigned = [row for row in cells if row["sample_id"] not in assigned]
            windows.append(
                {
                    "site_id": site,
                    "chronology_id": model,
                    "window": None,
                    "lower_inclusive_bp": None,
                    "upper_exclusive_bp": None,
                    "sample_count": len(sample_ids - assigned),
                    "query_slots": len(unassigned),
                    "native": status_counts(unassigned, "native_status"),
                    "source_augmented": status_counts(unassigned, "reporting_status"),
                    "status": "unavailable_window_membership",
                }
            )
            partition = [
                row
                for row in windows
                if row["site_id"] == site and row["chronology_id"] == model
            ]
            if sum(row["query_slots"] or 0 for row in partition) != len(cells):
                raise ValueError("Window partition does not conserve query slots")
    return {
        "site_totals": site_totals,
        "window_totals": windows,
        "scope": "Source reporting query slots, not independent grains or identified cereals. Alternative models remain separate; an unavailable window is not a measured zero.",
    }


def reader_trace(rows: list[dict[str, Any]], row_id: str) -> dict[str, Any]:
    """Trace one included or unavailable query through the reader projection."""
    selected = [row for row in rows if row["row_id"] == row_id]
    if len(selected) != 1:
        raise ValueError("Reporting row identity is missing or repeated")
    row = selected[0]
    return {
        key: row[key]
        for key in (
            "row_id",
            "sample_id",
            "dataset_id",
            "native_taxon_id",
            "source_unit",
            "native_status",
            "native_value",
            "reporting_status",
            "reported_value",
            "observed_panel_sums_json",
            "terrestrial_denominator_status",
            "independent_trials",
            "detection_probability",
            "effort_status",
            "identification_status",
            "age_use_status",
        )
    }
