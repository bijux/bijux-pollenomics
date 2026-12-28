"""Derive issued rows from separately retained sample and source evidence."""

from __future__ import annotations

from hashlib import sha256
import json
from typing import Any

from .reporting import reporting_state


def row_identity(sample_id: str, native_id: int) -> str:
    """A sample/concept query slot, not a new native count occurrence."""
    return (
        "reporting:"
        + sha256(
            json.dumps([sample_id, native_id], separators=(",", ":")).encode()
        ).hexdigest()[:24]
    )


def project_row(
    sample: dict[str, Any],
    target: dict[str, Any],
    cells: list[dict[str, Any]],
    constraint: dict[str, Any],
    source_ages: list[dict[str, Any]],
    original: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Derive every issued field from separate retained source inputs.

    This projection establishes internal consistency, not source authenticity
    or a fresh permission grant. It admits no unrecorded reporting protocol.
    """
    sid = sample["sample_id"]
    native = target["source_native_id"]
    ages = {sid: source_ages}
    if sample["source_use_status"] not in {"permitted", "blocked"} or constraint[
        "metadata_use_status"
    ] not in {"permitted", "unresolved"}:
        raise ValueError("Unrecognized source-use or metadata disposition")
    if any(
        constraint[key] != sample[key]
        for key in ("dataset_id", "collection_unit_id", "site_id", "country_code")
    ):
        raise ValueError("Metadata constraint changes native ownership")
    if any(
        cell["sample_id"] != sid
        or cell["source_taxon_id"] != native
        or cell["source_use_status"] != "permitted"
        or any(
            cell[key] != sample[key]
            for key in ("dataset_id", "collection_unit_id", "site_id", "country_code")
        )
        for cell in cells
    ):
        raise ValueError("Query observation changes source ownership or use")
    if sample["source_use_status"] == "blocked" and cells:
        raise ValueError("Blocked source carries an admitted query observation")
    permitted = sample["source_use_status"] == "permitted"
    state = reporting_state(
        present=bool(cells),
        value=cells[0]["exact_numeric_value"] if len(cells) == 1 else None,
        source_permitted=permitted,
        panel_present=sample["observation_rows"] > 0,
    )
    if (
        permitted
        and cells
        and (
            len(cells) != 1
            or any(
                (r["source_reported_name"], r["source_unit"])
                != (target["source_reported_name"], target["source_unit"])
                for r in cells
            )
        )
    ):
        state = {
            "status": "ambiguous",
            "reason": "repeated_or_conflicting_literal_source_channel",
            "reported_value": None,
        }
    elif (
        permitted
        and cells
        and any(r["native_pollen_status"] != "literal_source_pollen" for r in cells)
    ):
        state = {
            "status": "unavailable",
            "reason": "native_element_not_qualified_as_pollen",
            "reported_value": None,
        }
    elif (
        permitted
        and cells
        and any(r["reader_count_status"] != "count_candidate" for r in cells)
    ):
        state = {
            "status": "unavailable",
            "reason": "native_count_reader_refused",
            "reported_value": None,
        }
    extra = original.get(sid) if native == 3926 and permitted else None
    if extra is not None:
        if (
            constraint["metadata_use_status"] != "permitted"
            or extra["dataset_id"] != sample["dataset_id"]
            or extra["native_taxon_id"] != 3926
        ):
            raise ValueError(
                "Original correspondence changes its qualified owner or metadata use"
            )
        expected_native = reporting_state(
            present=extra["native_value"] is not None, value=extra["native_value"]
        )
        if (expected_native["status"], expected_native["reported_value"]) != (
            state["status"],
            state["reported_value"],
        ):
            raise ValueError(
                "Original correspondence contradicts retained native reporting"
            )
    recovered = (
        reporting_state(present=True, value=extra["original_value"])
        if extra is not None and extra["original_value"] is not None
        else state
    )
    return {
        "row_id": row_identity(sid, native),
        **{
            k: sample[k]
            for k in (
                "sample_id",
                "dataset_id",
                "collection_unit_id",
                "site_id",
                "country_code",
            )
        },
        "native_taxon_id": native,
        "source_name": target["source_reported_name"],
        "source_unit": target["source_unit"],
        "historical_lookup": target["author_lookup_target"],
        "identification_status": "needs_discussion_no_scientific_or_cultivation_admission",
        "source_use_status": sample["source_use_status"],
        "metadata_use_status": constraint["metadata_use_status"],
        "native_status": state["status"],
        "native_reason": state["reason"],
        "native_value": state["reported_value"],
        "reporting_status": recovered["status"],
        "reported_value": recovered["reported_value"],
        "original_status": extra["original_status"] if extra else None,
        "original_row_index": extra["original_row_index"] if extra else None,
        "original_column": "Sec.c [#]" if extra else None,
        "reported_source_names_json": json.dumps(
            [r["source_reported_name"] for r in cells]
        )
        if permitted
        else None,
        "reported_source_units_json": json.dumps([r["source_unit"] for r in cells])
        if permitted
        else None,
        "native_observation_ids_json": json.dumps([r["observation_id"] for r in cells])
        if permitted
        else None,
        "native_source_locators_json": json.dumps(
            [r["native_source_locator"] for r in cells]
        )
        if permitted
        else None,
        "window_memberships_json": json.dumps(
            [
                {
                    k: r.get(k)
                    for k in (
                        "chronology_id",
                        "chronology_claim_id",
                        "window",
                        "status",
                    )
                }
                for r in ages[sid]
            ]
        )
        if ages[sid]
        else None,
        "age_use_status": (
            "separately_assessed_conditional_source_models"
            if any(age.get("chronology_id") is not None for age in ages[sid])
            else "unavailable_native_chronology_identity"
            if any(
                age.get("status") == "unresolved_native_chronology_identity"
                for age in ages[sid]
            )
            else "unavailable_assessed_source_age_unreported_or_refused"
            if ages[sid]
            else "unavailable_source_age_use_not_assessed"
        ),
        "observed_panel_sums_json": sample["pollen_candidate_sums_by_exact_unit"]
        if permitted
        else None,
        "terrestrial_denominator_status": sample["terrestrial_denominator_status"],
        "independent_trials": None,
        "detection_probability": None,
        "effort_status": "unavailable_original_independent_effort_and_complete_reporting_protocol",
    }
