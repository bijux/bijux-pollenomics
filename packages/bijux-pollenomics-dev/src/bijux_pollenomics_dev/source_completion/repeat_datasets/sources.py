"""Bind repeat comparisons to native authorities and the complete source register."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.chronology.quality import (
    SOURCE_PROFILE,
)
from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_custody import checked_directory
from bijux_pollenomics.evidence.source_use.materialization import InternalResult

from ..pollen_count_balance.access import CountAccess
from ..pollen_count_balance.native import native_tokens, observation_token
from ..swedish_recent_ages.authorized_claims import (
    reconcile_authorized_claims,
)
from .access import PURPOSE, checked_projection
from .comparisons import compare_sites, literal_window_samples, matching_vector_leads
from .metadata import bind_permitted_metadata
from .methods import collect_method_fields
from .records import dataset_records, same_owner, source_depth_units, unique_rows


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


def collect(
    repository: Path,
    register: Path,
    register_sha256: str,
    *,
    source_use: CountAccess,
    chronology_use: Mapping[int, InternalResult],
) -> dict[str, Any]:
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
    if source_use.purpose != PURPOSE:
        raise ValueError("Repeat source-use purpose differs")
    expected_sources = {int(key.rsplit(":", 1)[1]) for key in selected}
    if (
        set(source_use.permitted) & set(source_use.refusals)
        or set(source_use.permitted) | set(source_use.refusals) != expected_sources
        or not set(source_use.metadata) <= expected_sources
        or not set(chronology_use) <= expected_sources
    ):
        raise ValueError("Repeat source-use outcomes differ from the selected roster")
    source_use.assert_unchanged()
    snapshot = evidence.manifest()["source_snapshot_id"]
    granted_counts: dict[str, dict[Any, Any]] = {}
    granted_metadata: dict[str, dict[Any, Any]] = {}
    granted_ages: dict[str, dict[Any, Any]] = {}
    for key in selected:
        identity = int(key.removeprefix("neotoma:dataset:"))
        for results, destination, classes in (
            (source_use.permitted, granted_counts, ("counts",)),
            (source_use.metadata, granted_metadata, ("metadata",)),
            (chronology_use, granted_ages, ("chronology", "metadata")),
        ):
            if identity in results:
                destination[key] = checked_projection(
                    results[identity],
                    native_key=key,
                    snapshot=snapshot,
                    data_classes=classes,
                )
    surfaces = {}
    for surface in ("datasets", "samples", "observations", "age_claims"):
        rows = []
        for source in evidence.rows(surface):
            row = source.payload()
            if row.get("dataset_id") in selected:
                if (
                    surface == "observations"
                    and row["dataset_id"] not in granted_counts
                ):
                    continue
                if surface == "age_claims" and row["dataset_id"] not in granted_ages:
                    continue
                rows.append(dict(row, source_locator=source.locator()))
        surfaces[surface] = rows
    native_samples = reconcile_registered_records(
        selected, expected_samples, surfaces["datasets"], surfaces["samples"]
    )
    for key, value in granted_counts.items():
        expected = {
            int(row["sample_id"].removeprefix("neotoma:sample:"))
            for row in native_samples.values()
            if row["dataset_id"] == key
        }
        if value.keys() != expected:
            raise ValueError(
                "Guarded count and registered repeat sample rosters differ"
            )
    tokens = (
        native_tokens(
            evidence,
            {
                key: row
                for key, row in native_samples.items()
                if row["dataset_id"] in granted_counts
            },
        )
        if granted_counts
        else {}
    )
    seen: set[str] = set()
    for observation in surfaces["observations"]:
        token = observation_token(observation, tokens, seen)
        observation["source_value_token"] = token["numeric_token"]
    if seen != tokens.keys():
        raise ValueError("Repeat measurements do not cover native occurrences")
    for key, value in granted_ages.items():
        reconcile_authorized_claims(
            value, [row for row in surfaces["age_claims"] if row["dataset_id"] == key]
        )
    bind_permitted_metadata(surfaces["datasets"], surfaces["samples"], granted_metadata)
    methods = collect_method_fields(evidence, source_use, set(selected))
    for dataset in surfaces["datasets"]:
        key = dataset["dataset_id"]
        dataset["collection_unit_metadata"] = methods[key].get("values", {})
        dataset["collection_unit_metadata_status"] = methods[key]["status"]
        dataset["collection_unit_metadata_presence"] = methods[key].get(
            "field_presence"
        )
        dataset["count_use_status"] = (
            "permitted" if key in granted_counts else "blocked"
        )
        dataset["chronology_use_status"] = (
            "permitted" if key in granted_ages else "blocked"
        )
    records = dataset_records(
        surfaces["datasets"],
        surfaces["samples"],
        surfaces["observations"],
        surfaces["age_claims"],
    )
    for record in records.values():
        record.dataset["depth_profile_status"] = (
            "explicit_unit_contradiction"
            if any(
                source_depth_units(sample) - {"cm"}
                for sample in record.samples.values()
            )
            else "documented_neotoma_cm"
        )
    pairs = compare_sites(records)
    for pair in pairs:
        pair["documented_depth_unit"] = (
            None
            if any(
                records[pair[key]].dataset["depth_profile_status"]
                == "explicit_unit_contradiction"
                for key in ("first_dataset_id", "second_dataset_id")
            )
            else "cm"
        )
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
    source_use.assert_unchanged()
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
        "source_depth_profile": {
            key: SOURCE_PROFILE[key]
            if key != "depth_contract_sources"
            else list(SOURCE_PROFILE[key])
            for key in ("name", "depth_unit", "depth_basis", "depth_contract_sources")
        },
        "register_support": support,
        "selected_sites": sorted(sites),
        "selected_datasets": sorted(selected),
        "selected_samples": len(expected_samples),
        "comparison_support": {
            "count_datasets": sorted(granted_counts),
            "metadata_datasets": sorted(granted_metadata),
            "chronology_datasets": sorted(granted_ages),
            "scope": "Only evaluated source projections enter comparisons; blocked classes remain unassessed, never zero observations.",
        },
        "selected_sample_ids_sha256": hashlib.sha256(
            json.dumps(sorted(expected_samples), separators=(",", ":")).encode()
        ).hexdigest(),
        "observation_rows": len(surfaces["observations"]),
        "age_claim_rows": len(surfaces["age_claims"]),
        "native_inputs": evidence.input_records(),
        "owner_evidence_status": evidence.owner_evidence_status,
        "scope": "Every registered assigned-SE site with multiple source datasets; other and country-unresolved register entities remain outside this comparison, not scientifically excluded.",
        "source_use": source_use.receipt(),
        "method_projection_evidence": {
            key: {field: value for field, value in result.items() if field != "values"}
            for key, result in methods.items()
        },
        "chronology_authorities": {
            str(key): [asdict(authority) for authority in result.authorities]
            for key, result in chronology_use.items()
        },
        "rights": "evaluated_per_source_private_analysis_derivative_and_internal_export; no_public_release_or_scientific_admission",
        "scientific_admission": "No source row, physical core, chronology, model input or independent event is admitted by this comparison.",
    }
