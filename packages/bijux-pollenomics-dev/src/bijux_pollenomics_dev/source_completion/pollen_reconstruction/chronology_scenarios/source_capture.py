"""Capture source-authorized observations and whole chronology model rosters."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from hashlib import sha256
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    age_temporal_posture,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)

from ...swedish_source_use.purposes import CHRONOLOGY_SCENARIOS
from ..observed_profiles.chronology_access import collect_profile_inputs
from ..observed_profiles.endpoints import review_endpoints
from ..observed_profiles.historical_policy import classify_occurrences, read_policy
from ..observed_profiles.historical_reference import compare_reference, read_reference

_REFERENCE_COLUMNS = {
    "samples": ("sample", "site", "unit", "dataset", "population"),
    "age-claims": (
        "sample",
        "chronologyid",
        "agetype",
        "age",
        "ageolder",
        "ageyounger",
    ),
    "cereal-rows": (
        "sample",
        "datum_ordinal_1",
        "native_id",
        "label",
        "lookup",
        "nisp",
        "part",
    ),
    "profile-windows": ("dataset", "chronology", "window", "sample_ids", "direct_nisp"),
    "pairs": (
        "dataset",
        "chronology",
        "site",
        "pattern",
        "older_witnesses",
        "younger_witnesses",
    ),
}


def _authority_inventory(
    register: Path,
    register_sha256: str,
    public_responses: Path,
    historical_records: Path | None,
) -> dict[str, str | None]:
    """Record both present and absent per-dataset authority inputs before use."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    raw = read_regular_file(register, max_bytes=64 * 1024 * 1024)
    if sha256(raw).hexdigest() != register_sha256:
        raise ValueError("Chronology register differs from its trusted pin")
    rows = pq.read_table(pa.BufferReader(raw)).to_pylist()
    ids = {
        int(row["dataset_id"].removeprefix("neotoma:dataset:"))
        for row in rows
        if row["entity_kind"] == "dataset"
    }
    paths = {public_responses / f"{identity}.json" for identity in ids}
    if historical_records is not None:
        paths |= {
            historical_records / f"datacite-{identity}-{ordinal}.json"
            for identity in ids
            for ordinal in (0, 1)
        }
    return {
        str(path): sha256(
            read_regular_file(path, max_bytes=128 * 1024 * 1024)
        ).hexdigest()
        if path.exists() or path.is_symlink()
        else None
        for path in sorted(paths)
    }


def assert_authority_inventory(inventory: Mapping[str, str | None]) -> None:
    """Refuse both changed authority bytes and a previously absent file appearing."""
    for name, expected in inventory.items():
        path = Path(name)
        actual = (
            sha256(read_regular_file(path, max_bytes=128 * 1024 * 1024)).hexdigest()
            if path.exists() or path.is_symlink()
            else None
        )
        if actual != expected:
            raise ValueError("Chronology authority inventory changed during use")


def prequalify_historical_profiles(
    samples: Sequence[Mapping[str, Any]],
    ages: Mapping[str, Sequence[dict[str, Any]]],
) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    """Withhold ambiguous complete model profiles from historical aggregation.

    The original authorized age roster remains unchanged. A model with more
    than one comparable source point at a sample has no unique assignment;
    no single claim is chosen to resolve that ambiguity.
    """
    sample_index = {row["sample_id"]: row for row in samples}
    if len(sample_index) != len(samples) or set(ages) - set(sample_index):
        raise ValueError("Historical age roster differs from source samples")
    comparable: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    profile_claims: dict[tuple[str, str], list[str]] = defaultdict(list)
    for sample_id, claims in ages.items():
        sample = sample_index[sample_id]
        for claim in claims:
            if (
                claim.get("subject_type") != "sample"
                or claim.get("subject_id") != sample_id
                or any(
                    claim.get(key) != sample.get(key)
                    for key in (
                        "dataset_id",
                        "collection_unit_id",
                        "site_id",
                        "country_code",
                    )
                )
            ):
                raise ValueError(
                    "Historical age claim owner differs from source sample"
                )
            model, claim_id, payload = (
                claim.get("chronology_id"),
                claim.get("chronology_claim_id"),
                claim.get("source_payload"),
            )
            if not isinstance(claim_id, str) or not claim_id:
                raise ValueError("Historical age claim identity is missing")
            if not isinstance(model, str) or not model:
                continue
            profile = (sample["dataset_id"], model)
            profile_claims[profile].append(claim_id)
            if (
                isinstance(payload, Mapping)
                and isinstance(payload.get("agetype"), str)
                and payload.get("agetype")
                in {"Calendar years BP", "Calibrated radiocarbon years BP"}
                and age_temporal_posture(payload)["comparability_status"]
                == "comparable"
            ):
                comparable[(sample["dataset_id"], model, sample_id)].append(claim_id)
    ambiguous = {key: ids for key, ids in comparable.items() if len(ids) > 1}
    rejected = {(dataset, model) for dataset, model, _sample in ambiguous}
    refusals = [
        {
            "dataset_id": dataset,
            "chronology_id": model,
            "reason": "multiple_comparable_source_points_for_one_sample_model",
            "rejected_claim_ids": sorted(profile_claims[(dataset, model)]),
            "ambiguous_samples": [
                {"sample_id": sample, "claim_ids": sorted(ids)}
                for (owner, candidate, sample), ids in sorted(ambiguous.items())
                if (owner, candidate) == (dataset, model)
            ],
        }
        for dataset, model in sorted(rejected)
    ]
    filtered = {
        sample_id: [
            claim
            for claim in claims
            if not isinstance(claim.get("chronology_id"), str)
            or (sample_index[sample_id]["dataset_id"], claim["chronology_id"])
            not in rejected
        ]
        for sample_id, claims in ages.items()
    }
    return filtered, refusals


def capture_scenarios(
    raw_root: Path,
    normalized_root: Path,
    register: Path,
    register_sha256: str,
    retained_screen: Path,
    *,
    policy: Path,
    capture_receipt: Path,
    trusted_capture_sha256: str,
    public_responses: Path,
    historical_records: Path | None,
    historical_lookup: Path,
    historical_lookup_sha256: str,
    historical_reference: Path | None = None,
    historical_reference_sha256: str | None = None,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
) -> dict[str, Any]:
    """Reconcile the registered source frame before any chronology comparison.

    Native model wrappers and controls remain source records, not selected or
    independently validated age models. The historical lookup is a provisional
    source-label sensitivity, not an admitted taxonomic crosswalk.
    """
    if (historical_reference is None) != (historical_reference_sha256 is None):
        raise ValueError(
            "Historical reference and its exact pin must be supplied together"
        )
    authority_inventory = _authority_inventory(
        register, register_sha256, public_responses, historical_records
    )
    counts, ages = collect_profile_inputs(
        raw_root,
        normalized_root,
        register,
        register_sha256,
        retained_screen,
        policy=policy,
        capture_receipt=capture_receipt,
        trusted_capture_sha256=trusted_capture_sha256,
        public_responses=public_responses,
        historical_records=historical_records,
        purpose=CHRONOLOGY_SCENARIOS,
        include_model_inventory=True,
        reviewer_records=reviewer_records,
        reviewer_context=reviewer_context,
        verify_reviewer=verify_reviewer,
    )
    targets, lookup_bytes = read_policy(
        historical_lookup, historical_lookup_sha256, counts["source_snapshot_id"]
    )
    occurrences = classify_occurrences(counts, targets)
    endpoint_ages, profile_refusals = prequalify_historical_profiles(
        counts["samples"], ages["ages"]
    )
    endpoint = review_endpoints(counts, occurrences, endpoint_ages, ages["refusals"])
    withheld_samples = {
        sample_id
        for sample_id, rows in ages["ages"].items()
        if len(endpoint_ages[sample_id]) < len(rows)
    }
    for row in endpoint["source_age_rows"]:
        if (
            row["sample_id"] in withheld_samples
            and row["status"] == "source_age_unreported"
        ):
            row["status"] = "source_age_withheld_ambiguous_model_profile"
    reference: dict[str, Any] = {"status": "not_compared"}
    if historical_reference is not None and historical_reference_sha256 is not None:
        source_use = counts["source_use"]
        if (
            source_use["blocked"]
            or ages["refusals"]
            or set(source_use["metadata_authorities"]) != set(source_use["permitted"])
        ):
            reference = {"status": "not_compared_source_use_refused"}
        elif profile_refusals:
            reference = {"status": "not_compared_ambiguous_model_profiles"}
        else:
            retained, raw = read_reference(
                historical_reference,
                historical_reference_sha256,
                selected_columns=_REFERENCE_COLUMNS,
            )
            reference = {
                **compare_reference(counts, endpoint, retained),
                "archive_sha256": sha256(raw).hexdigest(),
            }
            if (
                read_regular_file(historical_reference, max_bytes=256 * 1024 * 1024)
                != raw
            ):
                raise ValueError("Historical source witness changed during comparison")
    if read_regular_file(historical_lookup, max_bytes=16 * 1024 * 1024) != lookup_bytes:
        raise ValueError("Historical lookup changed during comparison")
    assert_authority_inventory(authority_inventory)
    return {
        "authority_inventory": authority_inventory,
        "source_use_purpose": CHRONOLOGY_SCENARIOS,
        "counts": counts,
        "age_authority": ages,
        "historical_lookup_sha256": sha256(lookup_bytes).hexdigest(),
        "historical_endpoints": endpoint,
        "historical_profile_refusals": profile_refusals,
        "historical_reference": reference,
        "scope": "private_unweighted_source_chronology_scenarios_no_model_taxon_or_lra_admission",
    }
