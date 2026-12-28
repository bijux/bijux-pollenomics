"""Compare native source representations without merging physical records."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.client import positive_native_id

from ...swedish_source_use.neotoma_json import native_json_text
from .sources import (
    DATASETS,
    HOLDOUT_PINS,
    REPEAT_REVIEW_SHA,
    SITE,
    UNIT,
    SourceEvidence,
)

SAMPLES_PER_DATASET = 77
SUPPLEMENT = (
    "https://essd.copernicus.org/articles/17/2007/2025/essd-17-2007-2025-supplement.pdf"
)


def _native_id(kind: str, value: str) -> int:
    prefix = f"neotoma:{kind}:"
    if not isinstance(value, str) or not value.startswith(prefix):
        raise ValueError(f"Storasjö {kind} identity differs")
    return positive_native_id(value.removeprefix(prefix), allow_decimal_text=True)


def _native_depth(value: Any) -> int | Decimal:
    if type(value) is int or isinstance(value, Decimal) and value.is_finite():
        return value
    raise ValueError("Storasjö reported depth must be a finite native number")


def _sample_indexes(download: dict[str, Any]) -> dict[int, dict[str, Any]]:
    samples = download["data"]["samples"]
    by_sample = {positive_native_id(row["sampleid"]): row for row in samples}
    depths = {_native_depth(row["depth"]) for row in samples}
    if (
        len(samples) != SAMPLES_PER_DATASET
        or len(by_sample) != len(samples)
        or len(depths) != len(samples)
    ):
        raise ValueError(
            "Storasjö sample identities and depth labels must be distinct within each owner"
        )
    return by_sample


def _legacy_pairs(
    holdout: dict[str, Any], owners: dict[int, dict[int, dict[str, Any]]]
) -> list[dict[str, Any]]:
    prior = holdout["parallel-dataset-review.json"]
    target = holdout["protocol.json"]["target"]
    inputs = holdout["input-manifest.json"]
    sites = holdout["inputs/metadata-SE.json.gz"]["sites"]
    if (
        _native_id("site", target["site_id"]) != SITE
        or _native_id("collection-unit", target["collection_unit_id"]) != UNIT
        or _native_id("dataset", target["selected_dataset_id"]) != DATASETS[0]
        or _native_id("dataset", target["excluded_parallel_dataset_id"]) != DATASETS[1]
        or inputs["target_sample_count"] != SAMPLES_PER_DATASET
        or inputs["parallel_dataset_excluded_sample_count"] != SAMPLES_PER_DATASET
        or len(sites) != 1
        or _native_id("site", sites[0]["site_id"]) != SITE
    ):
        raise ValueError("Storasjö legacy selection scope differs")
    selected = [_native_id("sample", key) for key in sites[0]["candidate_sample_ids"]]
    if (
        len(selected) != SAMPLES_PER_DATASET
        or set(selected) != owners[DATASETS[0]].keys()
    ):
        raise ValueError(
            "Storasjö legacy response must retain the exact selected source samples"
        )
    pairs: list[dict[str, Any]] = prior["sample_pairs"]
    for owner in DATASETS:
        key = f"neotoma:dataset:{owner}"
        ids = [_native_id("sample", row["sample_ids_by_dataset"][key]) for row in pairs]
        if len(ids) != SAMPLES_PER_DATASET or set(ids) != owners[owner].keys():
            raise ValueError(
                "Storasjö legacy pairs differ from the exact native sample owners"
            )
        if any(
            owners[owner][sample]["depth"] != row["depth"]
            for sample, row in zip(ids, pairs, strict=True)
        ):
            raise ValueError("Storasjö legacy row has a different reported depth")
    return pairs


def _multiset(rows: list[dict[str, Any]]) -> Counter[str]:
    return Counter(native_json_text(row) for row in rows)


def _chronologies(frozen: dict[int, dict[str, Any]]) -> dict[str, Any]:
    chronologies = {}
    for owner, response in frozen.items():
        records = response["chronologies"]["chronologies"]
        if len(records) != 1 or not isinstance(records[0]["chronology"], dict):
            raise ValueError("Storasjö frozen chronology population differs")
        chronologies[owner] = records[0]["chronology"]
    left, right = (chronologies[owner] for owner in DATASETS)
    controls = (left["chroncontrols"], right["chroncontrols"])
    return {
        "records": [
            {
                "dataset_id": owner,
                "chronology_id": positive_native_id(record["chronologyid"]),
                "control_rows": len(record["chroncontrols"]),
                "distinct_control_ids": len(
                    {
                        positive_native_id(row["chroncontrolid"])
                        for row in record["chroncontrols"]
                    }
                ),
            }
            for owner, record in chronologies.items()
        ],
        "reported_metadata_equal": native_json_text(left["chronology"])
        == native_json_text(right["chronology"]),
        "control_multisets_equal": _multiset(controls[0]) == _multiset(controls[1]),
        "physical_chronology_equivalence": "unresolved",
    }


def _candidate_controls(review: dict[str, Any]) -> list[dict[str, Any]]:
    owner_samples: dict[str, list[dict[str, Any]]] = {}
    for row in review["sample_roster"]:
        owner_samples.setdefault(row["dataset_id"], []).append(
            {
                field: row[field]
                for field in (
                    "site_id",
                    "collection_unit_id",
                    "sample_id",
                    "source_analysis_unit_id",
                    "source_depth",
                )
            }
        )
    entries = []
    for pair in review["pairs"]:
        if (
            pair["physical_core_identity"] != "not_established"
            or pair["documented_depth_unit"] != "cm"
        ):
            raise ValueError("Storasjö splice-control evidence requires reassessment")
        datasets = (pair["first_dataset_id"], pair["second_dataset_id"])
        samples = {owner: owner_samples[owner] for owner in datasets}
        for owner, rows in samples.items():
            profile_ids = {
                sample_id
                for level in pair["source_profiles"][owner]
                for sample_id in level["sample_ids"]
            }
            if (
                {row["sample_id"] for row in rows} != profile_ids
                or len(rows) != len(profile_ids)
                or any(row["site_id"] != pair["site_id"] for row in rows)
            ):
                raise ValueError(
                    "Candidate-splice profile and registered sample owners differ"
                )
        if sum(map(len, samples.values())) != pair["retained_sample_ids"]:
            raise ValueError("Candidate-splice sample census differs")
        entries.append(
            {
                "site_id": pair["site_id"],
                "dataset_ids": list(datasets),
                "source_samples_by_dataset": samples,
                "reported_depth_unit": pair["documented_depth_unit"],
                "depth_axis_evidence": pair["depth_axis_comparability"],
                "physical_core_evidence": pair["physical_core_identity"],
                "depth_offset": None,
                "hiatus_evidence": "unresolved",
                "physical_horizon_mapping": "unresolved",
            }
        )
    if len(entries) != 5 or len({row["site_id"] for row in entries}) != len(entries):
        raise ValueError("Swedish candidate-splice control population differs")
    return entries


def build_account(evidence: SourceEvidence) -> dict[str, Any]:
    """Join exact registered and held sample IDs to native frozen representations."""
    owners = {
        owner: _sample_indexes(response) for owner, response in evidence.frozen.items()
    }
    left, right = (owners[owner] for owner in DATASETS)
    if left.keys() & right.keys():
        raise ValueError("Storasjö source datasets reuse a native sample identity")
    registered_rows = [
        row
        for row in evidence.repeat_review["sample_roster"]
        if row["dataset_id"] in {f"neotoma:dataset:{owner}" for owner in DATASETS}
    ]
    registered = {(row["dataset_id"], row["sample_id"]): row for row in registered_rows}
    if len(registered_rows) != len(registered) or len(registered) != len(left) + len(
        right
    ):
        raise ValueError("Storasjö register must retain both complete native rosters")

    roster = []
    comparisons = []
    for pair in _legacy_pairs(evidence.holdout, owners):
        members = []
        for owner in DATASETS:
            dataset = f"neotoma:dataset:{owner}"
            sample_id = pair["sample_ids_by_dataset"][dataset]
            sample = owners[owner][_native_id("sample", sample_id)]
            row = registered.get((dataset, sample_id))
            if (
                row is None
                or _native_id("site", row["site_id"]) != SITE
                or _native_id("collection-unit", row["collection_unit_id"]) != UNIT
                or positive_native_id(row["source_analysis_unit_id"])
                != positive_native_id(sample["analysisunitid"])
                or row["source_depth"] != sample["depth"]
            ):
                raise ValueError(
                    "Storasjö register and frozen sample source owners differ"
                )
            members.append(sample)
            roster.append(
                {
                    "source_dataset_id": owner,
                    "native_sample_id": positive_native_id(sample["sampleid"]),
                    "native_analysis_unit_id": positive_native_id(
                        sample["analysisunitid"]
                    ),
                    "reported_depth_cm": sample["depth"],
                    "selected_in_legacy_holdout": owner == DATASETS[0],
                }
            )
        first, second = members
        comparisons.append(
            {
                "reported_depth_cm": pair["depth"],
                "native_sample_ids": [first["sampleid"], second["sampleid"]],
                "reported_analysis_unit_equal": first["analysisunitid"]
                == second["analysisunitid"],
                "reported_age_array_equal": native_json_text(first["ages"])
                == native_json_text(second["ages"]),
                "reported_datum_multiset_equal": _multiset(first["datum"])
                == _multiset(second["datum"]),
            }
        )
    return {
        "schema_version": "storasjo-source-provenance.v1",
        "source_site_id": SITE,
        "source_collection_unit_id": UNIT,
        "source_dataset_ids": list(DATASETS),
        "responses": evidence.responses,
        "response_snapshot_relation": "common_provider_snapshot_unverified",
        "historical_licences": {
            str(owner): list(records)
            for owner, records in evidence.historical_licences.items()
        },
        "dated_registry_metadata_readback": evidence.registry_readback,
        "historical_archive": evidence.legacy_archive,
        "reuse_scope": "historical DOI metadata and existing private repeat assessment; no raw release or newly admitted analytical use",
        "provider_replacement": "unresolved",
        "physical_sample_identity": "unresolved",
        "independent_record_denominator": "owned_by_swedish_repeat_dataset_review",
        "reported_chronology": _chronologies(evidence.frozen),
        "sample_roster": roster,
        "reported_depth_comparisons": comparisons,
        "legacy_holdout": {
            "source_dataset_id": DATASETS[0],
            "selected_samples": len(left),
            "parallel_source_samples_retained": len(right),
            "input_sha256": HOLDOUT_PINS,
        },
        "publication_inventory": {
            "citation": "Schild et al. (2025), LegacyVegetation Supplement S1",
            "source": SUPPLEMENT,
            "registered_dataset_id": 54004,
            "source_event": "STORA",
            "dataset_doi": "10.21233/39XJ-8455",
            "scope": "published input attribution; physical identity, provider replacement and independent validation unresolved",
        },
        "repeat_review_sha256": REPEAT_REVIEW_SHA,
        "candidate_physical_splice_controls": _candidate_controls(
            evidence.repeat_review
        ),
    }
