"""Account for the source frame before any temporal-pooling admission."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.endpoints import (
    EDGES,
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
    if age_granted & age_blocked or age_granted & blocked:
        raise ValueError("Chronology authority conflicts with source dispositions")
    if any(
        authority["purpose"] != TEMPORAL_POOLING
        for authority in ages["authorities"].values()
    ):
        raise ValueError("Chronology authority has a different purpose")
    samples = counts["samples"]
    ids = [row["sample_id"] for row in samples]
    if len(ids) != len(set(ids)):
        raise ValueError("Source sample roster contains duplicate identities")
    by_site: dict[str, list[dict[str, Any]]] = defaultdict(list)
    unassigned = 0
    for sample in samples:
        if sample["dataset_id"] not in granted | blocked:
            raise ValueError("Sample dataset is absent from count dispositions")
        if sample["dataset_id"] not in age_granted | age_blocked:
            raise ValueError("Sample dataset is absent from chronology dispositions")
        if sample["country_code"] == "SE":
            by_site[sample["site_id"]].append(sample)
        else:
            unassigned += 1
    rows = []
    for site, site_samples in sorted(by_site.items()):
        for lower, upper in zip(EDGES[:-1], EDGES[1:], strict=True):
            rows.append(
                {
                    "site_id": site,
                    "window_lower_cal_bp": lower,
                    "window_upper_cal_bp": upper,
                    "registered_site_samples": len(site_samples),
                    "status": "not_assessed_no_qualified_comparison_request",
                    "missing_request_inputs": [
                        "selected_chronology",
                        "compatible_pooled_counts",
                        "qualified_denominator",
                        "regional_input",
                        "shared_love_parameters",
                    ],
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
