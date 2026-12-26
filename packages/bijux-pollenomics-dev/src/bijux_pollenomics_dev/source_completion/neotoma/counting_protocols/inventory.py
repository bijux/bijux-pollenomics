"""Represent counting-protocol evidence without inferring unrecorded effort."""

from __future__ import annotations

import json
from typing import Any


def build_inventory(
    product: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Project an already authorized count audit into protocol dispositions.

    This function does not authenticate its argument. The production caller must
    obtain it from the source-accounting owner under the declared purpose.
    """
    if product["source_use"]["purpose"] != "swedish-counting-protocol-review":
        raise ValueError("The counting protocol use must be separately authorized")
    datasets = product["denominator_constraints"]
    samples = product["samples"]
    dataset_ids = [row["dataset_id"] for row in datasets]
    sample_ids = [row["sample_id"] for row in samples]
    if (
        len(datasets) != product["counts"]["datasets"]
        or len(samples) != product["counts"]["samples"]
        or len(set(dataset_ids)) != len(dataset_ids)
        or len(set(sample_ids)) != len(sample_ids)
        or any(row["dataset_id"] not in dataset_ids for row in samples)
    ):
        raise ValueError(
            "The source inventory does not reconcile to the registered roster"
        )
    evidence = {row["dataset_id"]: row for row in datasets}
    leads = {
        "neotoma:dataset:19913": "https://www.diva-portal.org/smash/get/diva2%3A165274/FULLTEXT01.pdf",
        "neotoma:dataset:53995": "https://lup.lub.lu.se/luur/download?fileOId=8985529&func=downloadFile&recordOId=8985524",
    }
    for row in samples:
        owner = evidence[row["dataset_id"]]
        if any(
            row[field] != owner[field]
            for field in ("site_id", "collection_unit_id", "country_code")
        ):
            raise ValueError("Registered sample owner differs from its source dataset")
    lead_context = {
        "neotoma:dataset:19913": "Giesecke 2004 p.14: at least 1000 pollen and spores in nearly all study samples; extended Picea count. Native sample linkage unverified.",
        "neotoma:dataset:53995": "Schroeder 2019 p.16: 1000 pollen per level in a Bussjösjön study. Native core and sample linkage unverified.",
    }
    dataset_rows = []
    for row in sorted(datasets, key=lambda item: item["dataset_id"]):
        permitted = row["metadata_use_status"] == "permitted"
        dataset_rows.append(
            {
                "dataset_id": row["dataset_id"],
                "site_id": row["site_id"],
                "collection_unit_id": row["collection_unit_id"],
                "country_code": row["country_code"],
                "metadata_use_status": row["metadata_use_status"],
                "same_site_literature_lead": leads.get(row["dataset_id"]),
                "literature_context": lead_context.get(row["dataset_id"]),
                "lead_to_source_sample_link": "not_verified",
                "source_notes_json": json.dumps(
                    row.get("source_notes"), ensure_ascii=False
                )
                if permitted
                else None,
                "source_notes_sha256": row.get("source_notes_sha256")
                if permitted
                else None,
                "source_doi": row.get("source_doi") if permitted else None,
                "source_attribution": row.get("source_attribution")
                if permitted
                else None,
                "primary_stopping_rule": "unverified"
                if permitted
                else "source_use_unresolved",
                "supplementary_scan": "unverified"
                if permitted
                else "source_use_unresolved",
                "backcalculation_sum": row.get("source_backcalculation_sum")
                if permitted
                else None,
                "backcalculation_scope": row.get("source_backcalculation_scope")
                if permitted
                else None,
                "observed_counting_effort": None,
                "original_terrestrial_sum": None,
            }
        )
    sample_rows = []
    for row in sorted(samples, key=lambda item: item["sample_id"]):
        owner = evidence[row["dataset_id"]]
        status = (
            "unverified"
            if owner["metadata_use_status"] == "permitted"
            and row["source_use_status"] == "permitted"
            else "source_use_unresolved"
        )
        sample_rows.append(
            {
                "sample_id": row["sample_id"],
                "dataset_id": row["dataset_id"],
                "site_id": row["site_id"],
                "collection_unit_id": row["collection_unit_id"],
                "country_code": row["country_code"],
                "source_use_status": row["source_use_status"],
                "primary_stopping_rule": status,
                "supplementary_scan": status,
                "endpoint_comparison": "withheld_unverified_protocol_and_cohort",
            }
        )
    return dataset_rows, sample_rows
