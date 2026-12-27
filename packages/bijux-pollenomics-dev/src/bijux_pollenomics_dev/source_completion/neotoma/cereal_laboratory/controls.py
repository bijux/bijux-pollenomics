"""Keep protocol-change diagnostics conditional on documented source evidence."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def synthetic_protocol_transition(
    first: Mapping[str, Any], second: Mapping[str, Any]
) -> dict[str, Any]:
    """Compare explicitly synthetic same-owner observations without zero-filling.

    A different analyst is a review lead, not proof that a protocol changed. A
    source-vocabulary warning requires explicitly documented schema information.
    """
    if (
        first.get("source_scope") != "synthetic_control"
        or second.get("source_scope") != "synthetic_control"
    ):
        raise ValueError("This control does not assess historical source records")
    keys = ("dataset_id", "site_id", "collection_unit_id", "chronology_id")
    if any(
        not isinstance(first.get(key), str)
        or not first[key]
        or first[key] != second.get(key)
        for key in keys
    ):
        raise ValueError("Protocol comparison requires one source and chronology")
    if (
        not isinstance(first.get("sample_id"), str)
        or not isinstance(second.get("sample_id"), str)
        or first["sample_id"] == second["sample_id"]
    ):
        raise ValueError("Protocol comparison requires distinct source samples")
    for row in (first, second):
        for key in ("coarse_cereal", "separate_rye"):
            value = row.get(key)
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError(
                    "Recorded count must be a nonnegative integer or unknown"
                )
        if (
            row.get("coarse_cereal") is not None
            and row.get("separate_rye") is not None
            and row["separate_rye"] > row["coarse_cereal"]
        ):
            raise ValueError("Synthetic nested rye exceeds its cereal total")
    first_schema, second_schema = (
        first.get("documented_vocabulary"),
        second.get("documented_vocabulary"),
    )
    documented = {"broad_cereal_only", "broad_cereal_and_separate_rye"}
    if first_schema not in documented or second_schema not in documented:
        assessment = "withheld_vocabulary_not_documented"
    elif first_schema != second_schema:
        assessment = "measurement_break_warning"
    else:
        assessment = "no_documented_vocabulary_change"
    return {
        "dataset_id": first["dataset_id"],
        "chronology_id": first["chronology_id"],
        "sample_ids": [first["sample_id"], second["sample_id"]],
        "source_analyst_change": "reported"
        if first.get("analyst") is not None
        and second.get("analyst") is not None
        and first["analyst"] != second["analyst"]
        else "not_established",
        "assessment": assessment,
        "coarse_cereal": [first.get("coarse_cereal"), second.get("coarse_cereal")],
        "separate_rye": [first.get("separate_rye"), second.get("separate_rye")],
        "unknown_is_not_zero": True,
        "preservation": "unestablished_without_source_specific_evidence",
        "scope": "synthetic_control_not_proof_of_historical_misidentification_or_cultivation",
    }
