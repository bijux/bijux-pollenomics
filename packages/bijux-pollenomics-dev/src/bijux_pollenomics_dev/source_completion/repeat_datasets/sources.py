"""Bind repeat comparisons to native authorities and the complete source register."""

from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_custody import checked_directory

from .comparisons import compare_sites, literal_window_samples, matching_vector_leads
from .records import dataset_records, same_owner, unique_rows


def bind_collection_metadata(
    datasets: list[dict[str, Any]], units: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Attach method metadata through the exact native collection-unit owner."""
    unit_index = unique_rows(units, "collection_unit_id")
    if set(unit_index) != {row["collection_unit_id"] for row in datasets}:
        raise ValueError("Repeat collection-unit source roster differs")
    output = []
    for dataset in datasets:
        unit = unit_index[dataset["collection_unit_id"]]
        if any(
            unit.get(key) != dataset.get(key) for key in ("site_id", "country_code")
        ):
            raise ValueError("Repeat collection-unit owner differs")
        output.append(dict(dataset, collection_unit_metadata=unit["source_payload"]))
    return output


def reconcile_registered_records(
    selected: dict[str, dict[str, Any]],
    expected_samples: dict[str, dict[str, Any]],
    datasets: list[dict[str, Any]],
    samples: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Require exact native keys and owners, rather than equal source totals."""
    native_datasets = unique_rows(datasets, "dataset_id")
    native_samples = unique_rows(samples, "sample_id")
    if (
        native_datasets.keys() != selected.keys()
        or native_samples.keys() != expected_samples.keys()
    ):
        raise ValueError("Native and registered repeat dataset/sample rosters differ")
    for key, row in native_datasets.items():
        if not same_owner(row, selected[key]):
            raise ValueError("Registered repeat dataset owner differs")
    for key, row in native_samples.items():
        if not same_owner(row, expected_samples[key]):
            raise ValueError("Registered repeat sample owner differs")
    return native_samples


def collect(repository: Path, register: Path, register_sha256: str) -> dict[str, Any]:
    """Compare every multi-dataset assigned Swedish source site, retaining unknowns."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    from ..swedish_register.coverage import coverage

    repository = checked_directory(repository)
    register = checked_directory(register.parent) / register.name
    raw = read_regular_file(register, max_bytes=16_000_000)
    if hashlib.sha256(raw).hexdigest() != register_sha256:
        raise ValueError("Repeat comparison register identity differs")
    table = pq.read_table(pa.BufferReader(raw))
    support = coverage(table)
    registered = table.to_pylist()
    dataset_owners = unique_rows(
        [row for row in registered if row["entity_kind"] == "dataset"], "dataset_id"
    )
    samples = unique_rows(
        [row for row in registered if row["entity_kind"] == "sample"], "sample_id"
    )
    counts = Counter(
        row["site_id"] for row in dataset_owners.values() if row["country_code"] == "SE"
    )
    sites = {key for key, count in counts.items() if count > 1}
    selected = {
        key: row
        for key, row in dataset_owners.items()
        if row["site_id"] in sites and row["country_code"] == "SE"
    }
    if not selected:
        raise ValueError("No repeated assigned Swedish datasets in this register")
    expected_samples = {
        key: row for key, row in samples.items() if row["dataset_id"] in selected
    }
    evidence = read_neotoma_evidence(
        repository / "data/neotoma/raw/neotoma_pollen_dataset_downloads",
        repository / "data/neotoma/relational",
    )
    if (
        hashlib.sha256(evidence.manifest_bytes).hexdigest()
        != support["provenance"]["relational_manifest_sha256"]
    ):
        raise ValueError("Repeat comparison and register source editions differ")
    surfaces = {}
    for surface in ("datasets", "samples", "observations", "age_claims"):
        rows = []
        for source in evidence.rows(surface):
            row = source.payload()
            if row.get("dataset_id") in selected:
                rows.append(dict(row, source_locator=source.locator()))
        surfaces[surface] = rows
    native_samples = reconcile_registered_records(
        selected, expected_samples, surfaces["datasets"], surfaces["samples"]
    )
    selected_units = {row["collection_unit_id"] for row in selected.values()}
    units = []
    for source in evidence.rows("collection_units"):
        row = source.payload()
        if row["collection_unit_id"] in selected_units:
            units.append(row)
    records = dataset_records(
        bind_collection_metadata(surfaces["datasets"], units),
        surfaces["samples"],
        surfaces["observations"],
        surfaces["age_claims"],
    )
    pairs = compare_sites(records)
    by_dataset = defaultdict(list)
    for row in surfaces["age_claims"]:
        if isinstance(row.get("chronology_id"), str):
            by_dataset[row["dataset_id"]].append(row["chronology_id"])
    endpoint_claims = [
        {
            "dataset_id": key,
            "chronology_id": model,
            "source_point_window": "0 <= calibrated BP point < 350",
            "sample_ids": literal_window_samples(record, model, 0, 350),
            "status": "literal_source_label_audit_not_chronology_selection",
        }
        for key, record in sorted(records.items())
        for model in sorted(set(by_dataset[key]))
    ]
    evidence.assert_unchanged()
    if read_regular_file(register, max_bytes=16_000_000) != raw:
        raise ValueError("Register changed during repeat comparison")
    return {
        "pairs": pairs,
        "sample_roster": [
            {
                "sample_id": key,
                "dataset_id": row["dataset_id"],
                "collection_unit_id": row["collection_unit_id"],
                "site_id": row["site_id"],
                "source_depth": row["source_depth"],
                "source_analysis_unit_id": row["source_analysis_unit_id"],
                "source_analysis_unit_name": row["source_analysis_unit_name"],
                "source_sample_name": row["source_sample_name"],
                "source_sample_analysts": row["source_sample_analysts"],
                "source_locator": row["source_locator"],
            }
            for key, row in sorted(native_samples.items())
        ],
        "matching_vector_leads": matching_vector_leads(records),
        "endpoint_claims": endpoint_claims,
        "register_sha256": register_sha256,
        "register_support": support,
        "selected_sites": sorted(sites),
        "selected_datasets": sorted(selected),
        "selected_samples": len(expected_samples),
        "selected_sample_ids_sha256": hashlib.sha256(
            json.dumps(sorted(expected_samples), separators=(",", ":")).encode()
        ).hexdigest(),
        "observation_rows": len(surfaces["observations"]),
        "age_claim_rows": len(surfaces["age_claims"]),
        "native_inputs": evidence.input_records(),
        "owner_evidence_status": evidence.owner_evidence_status,
        "scope": "Every registered assigned-SE site with multiple source datasets; other and country-unresolved register entities remain outside this comparison, not scientifically excluded.",
        "rights": "private_source_review_only; analytical_and_redistribution_permissions_not_established",
        "scientific_admission": "No source row, physical core, chronology, model input or independent event is admitted by this comparison.",
    }
