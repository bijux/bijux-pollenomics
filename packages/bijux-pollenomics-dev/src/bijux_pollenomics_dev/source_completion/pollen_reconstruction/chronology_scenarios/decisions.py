"""Describe native chronology rosters without selecting a source model."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    age_temporal_posture,
)
from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import (
    invalid_default_chronology_reference,
    optional_source_id,
    source_reference_matches,
)

from ..observed_profiles.chronology_claims import ambiguous_model_claims
from ..observed_profiles.endpoints import source_window


def _unit_reference(inventory: Mapping[str, Any]) -> tuple[str, str | None]:
    """Retain the source unit reference separately from per-model flags."""
    field = inventory.get("collection_unit_default_chronology")
    use_status = inventory.get("collection_unit_reference_use_status")
    if use_status == "withheld":
        reason = inventory.get("collection_unit_reference_refusal")
        if field is not None or not isinstance(reason, str) or not reason:
            raise ValueError("Withheld unit reference must not expose a source value")
        return "reference_use_refused", None
    if use_status not in (None, "authorized"):
        raise ValueError("Unit reference use status is invalid")
    if field is None:
        if use_status == "authorized":
            raise ValueError("Authorized unit reference field state is missing")
        return "not_supplied", None
    if not isinstance(field, Mapping) or type(field.get("present")) is not bool:
        raise ValueError("Native unit default field state is invalid")
    value = field.get("value")
    if not field["present"]:
        if value is not None:
            raise ValueError("Omitted unit default cannot carry a value")
        return "omitted", None
    if value is None:
        return "null", None
    if invalid_default_chronology_reference(value):
        return "invalid", None
    reference = optional_source_id(value)
    return (
        ("source_reference", reference) if reference is not None else ("invalid", None)
    )


def source_decisions(
    samples: Sequence[Mapping[str, Any]],
    ages: Mapping[str, Sequence[Mapping[str, Any]]],
    model_inventory: Mapping[str, Mapping[str, Any]],
    *,
    age_refusals: Mapping[str, str] | None = None,
    age_field_states: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Bind each source sample to each complete dataset/model alternative.

    Inputs must come from a separately authorized and reconciled source
    transaction. The historical point-window owner is reused; its windows are
    conditional source assignments, not an approved chronology or posterior.
    """
    by_dataset: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    owners: dict[str, Mapping[str, Any]] = {}
    for sample in samples:
        sid, dataset, site, unit = (
            sample.get(key)
            for key in ("sample_id", "dataset_id", "site_id", "collection_unit_id")
        )
        if (
            any(
                not isinstance(value, str) or not value
                for value in (sid, dataset, site, unit)
            )
            or sid in owners
        ):
            raise ValueError(
                "Source sample identities and owners must be complete and unique"
            )
        assert isinstance(sid, str) and isinstance(dataset, str)
        owners[sid] = sample
        by_dataset[dataset].append(sample)
    refused = dict(age_refusals or {})
    if (
        set(model_inventory) & refused.keys()
        or set(by_dataset) != set(model_inventory) | refused.keys()
        or any(not isinstance(reason, str) or not reason for reason in refused.values())
    ):
        raise ValueError("Every source dataset needs a model inventory or a refusal")
    granted_samples = {
        row["sample_id"]
        for dataset, roster in by_dataset.items()
        if dataset not in refused
        for row in roster
    }
    if set(ages) != granted_samples:
        raise ValueError("Granted source sample and age rosters must agree")
    if age_field_states is not None:
        if set(age_field_states) != granted_samples:
            raise ValueError("Native age field-state roster differs")
        for sid, state in age_field_states.items():
            present, null, count = (
                state.get("ages_present"),
                state.get("ages_null"),
                state.get("occurrences"),
            )
            if (
                type(present) is not bool
                or type(null) is not bool
                or type(count) is not int
                or count < 0
                or count != len(ages[sid])
                or (null and not present)
                or ((not present or null) and count)
            ):
                raise ValueError("Native age field state is not reconciled")
    references_by_unit: dict[str, set[tuple[str, str | None]]] = defaultdict(set)
    for dataset, inventory in model_inventory.items():
        unit = by_dataset[dataset][0]["collection_unit_id"]
        references_by_unit[unit].add(_unit_reference(inventory))
    decisions: list[dict[str, Any]] = []
    memberships: list[dict[str, Any]] = []
    unbound: list[dict[str, Any]] = []
    seen_claims: set[str] = set()
    for dataset, roster in sorted(by_dataset.items()):
        roster = sorted(roster, key=lambda row: row["sample_id"])
        site, unit = roster[0]["site_id"], roster[0]["collection_unit_id"]
        if any(
            row["site_id"] != site or row["collection_unit_id"] != unit
            for row in roster
        ):
            raise ValueError("A source dataset changes site or collection unit")
        if dataset in refused:
            decisions.append(
                {
                    "dataset_id": dataset,
                    "site_id": site,
                    "collection_unit_id": unit,
                    "chronology_id": None,
                    "status": "source_age_use_refused",
                    "sample_point_windows": None,
                    "reason": refused[dataset],
                    "source_sample_count": len(roster),
                    "selection": "unresolved",
                }
            )
            continue
        inventory = model_inventory[dataset]
        if any(
            f"neotoma:{kind}:{inventory.get(field)}" != expected
            for kind, field, expected in (
                ("dataset", "dataset_id", dataset),
                ("site", "site_id", site),
                ("collection-unit", "collection_unit_id", unit),
            )
        ):
            raise ValueError("Native model inventory has a different owner")
        container = inventory.get("chronologies")
        if (
            not isinstance(container, Mapping)
            or type(container.get("present")) is not bool
        ):
            raise ValueError("Native chronology field state is missing")
        present, wrappers = container["present"], container.get("value")
        if not present and wrappers is not None:
            raise ValueError("An omitted chronology field cannot carry a value")
        if wrappers is not None and not isinstance(wrappers, list):
            raise ValueError("Native chronology field is not a list or null")
        models: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
        unidentified = 0
        for wrapper in wrappers or []:
            record = wrapper.get("chronology") if isinstance(wrapper, Mapping) else None
            native = record.get("chronologyid") if isinstance(record, Mapping) else None
            if type(native) is not int or native <= 0:
                unidentified += 1
                continue
            assert isinstance(record, Mapping)
            models[
                f"{unit.replace('collection-unit:', 'chronology:')}:{native}"
            ].append(record)
        claims: dict[tuple[str, str], list[Mapping[str, Any]]] = defaultdict(list)
        for sample in roster:
            sid = sample["sample_id"]
            for claim in ages[sid]:
                claim_id = claim.get("chronology_claim_id")
                if (
                    not isinstance(claim_id, str)
                    or not claim_id
                    or claim_id in seen_claims
                    or claim.get("subject_id") != sid
                    or any(
                        claim.get(key) != sample.get(key)
                        for key in (
                            "dataset_id",
                            "site_id",
                            "collection_unit_id",
                            "country_code",
                        )
                    )
                ):
                    raise ValueError("Sample age identity or owner differs")
                seen_claims.add(claim_id)
                model = claim.get("chronology_id")
                if not isinstance(claim.get("source_payload"), Mapping):
                    raise ValueError("Native sample age payload is missing")
                if not isinstance(model, str) or model not in models:
                    unbound.append(
                        {
                            "dataset_id": dataset,
                            "sample_id": sid,
                            "chronology_claim_id": claim_id,
                            "chronology_id": model,
                            "status": "source_model_unavailable_or_unidentified",
                        }
                    )
                else:
                    claims[(sid, model)].append(claim)
        if not models or unidentified:
            decisions.append(
                {
                    "dataset_id": dataset,
                    "site_id": site,
                    "collection_unit_id": unit,
                    "chronology_id": None,
                    "status": "unidentified_or_unavailable_source_models",
                    "source_sample_count": len(roster),
                    "sample_point_windows": None,
                    "chronology_field": "omitted"
                    if not present
                    else "null"
                    if wrappers is None
                    else "list",
                    "unidentified_model_count": unidentified,
                    "selection": "unresolved",
                }
            )
        reference_status, reference = _unit_reference(inventory)
        if any(
            status == "reference_use_refused" for status, _ in references_by_unit[unit]
        ):
            reference_status, reference = "reference_use_refused", None
        elif len(references_by_unit[unit]) > 1:
            reference_status, reference = "conflicting_dataset_unit_references", None
        elif reference_status == "source_reference" and not any(
            source_reference_matches(records[0].get("chronologyid"), reference)
            for records in models.values()
        ):
            reference_status = "unmatched_source_reference"
        for model_id, records in sorted(models.items()):
            model = records[0]
            details = model.get("chronology")
            details = details if isinstance(details, Mapping) else {}
            default = details.get("isdefault")
            controls = model.get("chroncontrols")
            duplicates = len(records) != 1
            ambiguous = any(
                ambiguous_model_claims(claims[(sample["sample_id"], model_id)])
                for sample in roster
            )
            source_windows = 0
            for sample in roster:
                sid = sample["sample_id"]
                source_claims = sorted(
                    claims[(sid, model_id)], key=lambda row: row["chronology_claim_id"]
                )
                window = (
                    source_window(source_claims[0]["source_payload"])
                    if len(source_claims) == 1 and not duplicates and not ambiguous
                    else None
                )
                source_windows += int(window is not None)
                field_state = (
                    age_field_states.get(sid) if age_field_states is not None else None
                )
                age_field = (
                    "not_supplied"
                    if field_state is None
                    else "omitted"
                    if not field_state["ages_present"]
                    else "null"
                    if field_state["ages_null"]
                    else "empty_array"
                    if field_state["occurrences"] == 0
                    else "records_present"
                )
                payload = (
                    source_claims[0]["source_payload"]
                    if len(source_claims) == 1
                    else {}
                )
                posture = (
                    age_temporal_posture(payload) if payload and not duplicates else {}
                )
                point = payload.get("age")
                overflow = (
                    posture.get("comparability_status") == "comparable"
                    and isinstance(point, (int, float))
                    and not isinstance(point, bool)
                    and point >= 11700
                )
                memberships.append(
                    {
                        "source_age_field_state": age_field,
                        "source_comparability_status": posture.get(
                            "comparability_status"
                        ),
                        "historical_point_slot": window
                        if window is not None
                        else "at_or_above_11700_bp"
                        if overflow
                        else None,
                        "source_age_type": payload.get("agetype"),
                        "source_model_age_type": details.get("modelagetype"),
                        "model_age_type_relation": (
                            "unresolved_missing_or_invalid_type"
                            if not isinstance(details.get("modelagetype"), str)
                            or not details.get("modelagetype")
                            or not isinstance(payload.get("agetype"), str)
                            or not payload.get("agetype")
                            else "same_reported_type_unreviewed"
                            if details["modelagetype"] == payload["agetype"]
                            else "different_reported_types_unresolved"
                        ),
                        "source_age_value": payload.get("age"),
                        "source_age_younger": payload.get("ageyounger"),
                        "source_age_older": payload.get("ageolder"),
                        "dataset_id": dataset,
                        "site_id": site,
                        "collection_unit_id": unit,
                        "chronology_id": model_id,
                        "sample_id": sid,
                        "chronology_claim_ids": [
                            row["chronology_claim_id"] for row in source_claims
                        ],
                        "window": window,
                        "status": "source_point_window"
                        if window is not None
                        else "no_source_age_for_model"
                        if not source_claims
                        else "duplicate_source_model_or_age"
                        if duplicates or ambiguous
                        else "source_point_unavailable_or_outside_windows",
                    }
                )
            decisions.append(
                {
                    "dataset_id": dataset,
                    "site_id": site,
                    "collection_unit_id": unit,
                    "chronology_id": model_id,
                    "source_model_name": details.get("chronologyname"),
                    "source_model_age_type": details.get("modelagetype"),
                    "source_default": default if type(default) is bool else None,
                    "collection_unit_reference_status": reference_status,
                    "collection_unit_reference_refusal": (
                        inventory.get("collection_unit_reference_refusal")
                        or "another_dataset_in_shared_unit_was_withheld"
                    )
                    if reference_status == "reference_use_refused"
                    else None,
                    "collection_unit_default_reference": reference,
                    "selected_by_collection_unit_reference": (
                        source_reference_matches(model.get("chronologyid"), reference)
                        if reference_status == "source_reference" and not duplicates
                        else None
                    ),
                    "control_count": len(controls)
                    if isinstance(controls, list)
                    else None,
                    "control_status": "reported_list"
                    if isinstance(controls, list)
                    else "omitted"
                    if "chroncontrols" not in model
                    else "null_or_invalid",
                    "source_sample_count": len(roster),
                    "sample_point_windows": None
                    if ambiguous or duplicates
                    else source_windows,
                    "status": "duplicate_source_model_identifier"
                    if duplicates
                    else "ambiguous_source_model"
                    if ambiguous
                    else "conditional_unreviewed_source_model",
                    "selection": "unresolved",
                    "age_units": "native_source_type_and_BP_datum_not_inferred",
                    "bounds_semantics": "source_fields_not_a_joint_age_posterior",
                }
            )
    for decision in decisions:
        decision["selection_rationale"] = (
            "no_independent_scientific_selection_established"
        )
    return {
        "decisions": decisions,
        "memberships": memberships,
        "unbound_age_claims": sorted(
            unbound, key=lambda row: row["chronology_claim_id"]
        ),
        "scope": "private_conditional_source_points_no_model_selection_or_scientific_admission",
    }
