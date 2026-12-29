"""Keep source chronology model ambiguity consistent across consumers."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import Any


def ambiguous_model_claims(claims: Sequence[object]) -> bool:
    """Do not select among multiple source claims for one sample and model."""
    return len(claims) > 1


def prequalify_historical_profiles(
    samples: Sequence[Mapping[str, Any]],
    ages: Mapping[str, Sequence[dict[str, Any]]],
    *,
    require_subject_type: bool = True,
) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    """Withhold ambiguous complete model profiles from historical aggregation.

    The original authorized age roster remains unchanged. Multiple source
    claims for one sample and model withhold that whole model, even when only
    one claim has a comparable point.
    """
    sample_index = {row["sample_id"]: row for row in samples}
    if len(sample_index) != len(samples) or set(ages) - set(sample_index):
        raise ValueError("Historical age roster differs from source samples")
    claims_by_sample: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    profile_claims: dict[tuple[str, str], list[str]] = defaultdict(list)
    for sample_id, claims in ages.items():
        sample = sample_index[sample_id]
        for claim in claims:
            if (
                claim.get("subject_type")
                not in ({"sample"} if require_subject_type else {"sample", None})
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
            model, claim_id = (
                claim.get("chronology_id"),
                claim.get("chronology_claim_id"),
            )
            if not isinstance(claim_id, str) or not claim_id:
                raise ValueError("Historical age claim identity is missing")
            if not isinstance(model, str) or not model:
                continue
            unit = sample.get("collection_unit_id")
            if isinstance(unit, str) and unit.startswith("neotoma:collection-unit:"):
                payload = claim.get("source_payload")
                native = (
                    payload.get("chronologyid")
                    if isinstance(payload, Mapping)
                    else None
                )
                if (
                    type(native) is not int
                    or native <= 0
                    or model
                    != unit.replace("collection-unit:", "chronology:") + f":{native}"
                ):
                    raise ValueError(
                        "Historical claim model differs from its native reference"
                    )
            profile = (sample["dataset_id"], model)
            profile_claims[profile].append(claim_id)
            claims_by_sample[(sample["dataset_id"], model, sample_id)].append(claim_id)
    ambiguous = {
        key: ids for key, ids in claims_by_sample.items() if ambiguous_model_claims(ids)
    }
    rejected = {(dataset, model) for dataset, model, _sample in ambiguous}
    refusals = [
        {
            "dataset_id": dataset,
            "chronology_id": model,
            "reason": "multiple_source_claims_for_one_sample_model",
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
