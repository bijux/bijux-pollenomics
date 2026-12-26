"""Classify source-owned signed calendar points without changing admission."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from bijux_pollenomics.analysis.lra.materialization.models import canonical_bytes
from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    age_temporal_posture,
    require_neotoma_point_age,
)


def classify_claim(claim: Mapping[str, Any]) -> str:
    """Distinguish signed points from intervals crossing BP zero.

    Classification describes an unselected source claim, not a calibrated age
    posterior, a chronology decision, an independent replicate or an LRA input.
    """
    native = claim.get("source_payload")
    if not isinstance(native, dict):
        raise ValueError("Native age payload is unavailable")
    if any(
        field not in claim
        for field in (
            "source_age_type",
            "source_age_unit",
            "source_age_value",
            "source_age_younger",
            "source_age_older",
            "comparability_status",
            "calibration_status",
            "admission_reason",
            "refusal_reason",
            "younger_bp",
            "older_bp",
        )
    ):
        raise ValueError("Projected age claim is incomplete")
    for projected, original in (
        ("source_age_type", "agetype"),
        ("source_age_value", "age"),
        ("source_age_younger", "ageyounger"),
        ("source_age_older", "ageolder"),
    ):
        if canonical_bytes(claim.get(projected)) != canonical_bytes(
            native.get(original)
        ):
            raise ValueError("Age projection differs from its native payload")
    posture = age_temporal_posture(native)
    if (
        claim.get("comparability_status") != posture["comparability_status"]
        or claim.get("calibration_status") != posture["calibration_status"]
        or claim.get("admission_reason") != posture["reason_code"]
        or claim.get("refusal_reason")
        != (
            posture["reason_code"]
            if posture["comparability_status"] == "refused"
            else None
        )
        or any(
            canonical_bytes(claim[field]) != canonical_bytes(posture[field])
            for field in ("younger_bp", "older_bp")
        )
    ):
        raise ValueError("Age posture differs from its native payload")
    if (
        native.get("agetype")
        not in {
            "Calibrated radiocarbon years BP",
            "Calendar years BP",
        }
        or claim.get("source_age_unit") != "year"
    ):
        return "unresolved_calendar_basis"
    if posture["reason_code"] not in {None, "negative_bp"}:
        return "unresolved_source_interval"
    try:
        point = require_neotoma_point_age(
            native.get("age"),
            younger_bp=native.get("ageyounger"),
            older_bp=native.get("ageolder"),
            allow_negative_bp=True,
        )
    except ValueError:
        return "unresolved_source_interval"
    if point < 0:
        return "negative_source_point"
    if any(
        isinstance(value, (int, float)) and not isinstance(value, bool) and value < 0
        for value in (native.get("ageyounger"), native.get("ageolder"))
    ):
        return "nonnegative_point_crossing_zero"
    return "nonnegative_source_point"
