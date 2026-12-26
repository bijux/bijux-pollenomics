"""Classify source chronology leads without selecting a chronology or inventing ages."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import math
from typing import Any, cast


@dataclass(frozen=True)
class AgeRecoveryRoute:
    """One sample route and all observed refusal reasons; never an admission."""

    route: str
    claim_ids: tuple[str, ...]
    secondary_reasons: tuple[str, ...]


def _number(value: object) -> bool:
    return type(value) is int or (type(value) is float and math.isfinite(value))


def classify_refused_sample(
    sample_id: str, claims: Sequence[Mapping[str, Any]]
) -> AgeRecoveryRoute:
    """Partition a refused sample by all its owned source claims.

    A negative point takes precedence over a negative bound around a nonnegative
    point, followed by homogeneous varve and radiocarbon context. Missing and
    unrecognized combinations remain visible as unresolved leads. This ordering
    describes the source screen only; it cannot recover, calibrate or select an age.
    """
    if not isinstance(sample_id, str) or not sample_id:
        raise ValueError("A source sample identity is required")
    ids: set[str] = set()
    reasons: set[str] = set()
    negative_points: list[int | float] = []
    invalid_negative_point = False
    for claim in claims:
        claim_id = claim.get("chronology_claim_id")
        if (
            not isinstance(claim_id, str)
            or not claim_id
            or claim_id in ids
            or claim.get("subject_id") != sample_id
            or claim.get("subject_type") != "sample"
        ):
            raise ValueError("Age claims must have distinct sample-owned identities")
        ids.add(claim_id)
        required = (
            "source_age_type",
            "source_age_value",
            "source_age_younger",
            "source_age_older",
            "refusal_reason",
            "comparability_status",
        )
        if any(field not in claim for field in required):
            raise ValueError("Age claim is missing source fields")
        comparability = claim["comparability_status"]
        if comparability == "comparable":
            raise ValueError("A refused sample cannot have a comparable source claim")
        if not isinstance(comparability, str) or comparability not in {
            "context_only",
            "refused",
            "unresolved",
        }:
            raise ValueError("Age claim comparability status is not recognized")
        age_type = claim["source_age_type"]
        if age_type is not None and not isinstance(age_type, str):
            raise ValueError("Age type must be text or null")
        for field in required[1:4]:
            value = claim[field]
            if value is not None and not _number(value):
                raise ValueError("Source age values must be finite numbers or null")
        reason = claim.get("refusal_reason")
        if reason is not None:
            if not isinstance(reason, str) or not reason:
                raise ValueError("A refusal reason must be a nonempty string or null")
            reasons.add(reason)
            if reason == "negative_bp":
                value = claim.get("source_age_value")
                has_negative_source = any(
                    _number(claim[field]) and cast(int | float, claim[field]) < 0
                    for field in (
                        "source_age_value",
                        "source_age_younger",
                        "source_age_older",
                    )
                )
                if _number(value) and has_negative_source:
                    negative_points.append(cast(int | float, value))
                else:
                    invalid_negative_point = True
    if invalid_negative_point:
        route = "unresolved_negative_point"
    elif negative_points:
        route = (
            "negative_refused_point"
            if min(negative_points) < 0
            else "nonnegative_point_refused_negative_bound"
        )
    elif not claims:
        route = "no_source_age_claim"
    elif all(
        all(
            claim.get(field) is None
            for field in (
                "source_age_type",
                "source_age_value",
                "source_age_younger",
                "source_age_older",
            )
        )
        for claim in claims
    ):
        route = "no_typed_or_numeric_age"
    elif all(claim.get("source_age_type") == "Varve years BP" for claim in claims):
        route = "varve_only"
    elif all(
        claim.get("source_age_type") == "Radiocarbon years BP" for claim in claims
    ):
        route = "radiocarbon_only"
    else:
        route = "unresolved_other"
    return AgeRecoveryRoute(route, tuple(sorted(ids)), tuple(sorted(reasons)))
