"""Enumerate authorized native chronology alternatives without selecting models."""

from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
from typing import Any

from ...swedish_source_use.neotoma_json import decode_neotoma_source, native_json_text
from ..observed_profiles.endpoints import source_window
from .planning import source_windows
from .source_preparation import PreparedObservations

QUANTITIES = ("open_vegetation", "cereals")
METHODS = ("observed_window_profile", "regional_reveals", "local_love")


def chronology_scenarios(prepared: PreparedObservations) -> dict[str, Any]:
    """Keep every authorized source header and sample claim as a child axis.

    A source-point window is a conditional source label, not an age-model
    selection, interval allocation, pooling approval or duration measurement.
    Native dataset editions sharing a collection unit remain separate records.
    """
    source = decode_neotoma_source(prepared.chronology_bytes)
    model_rosters = source.get("model_rosters", {})
    declared_datasets = {
        f"neotoma:dataset:{dataset}"
        for _site, _unit, dataset in prepared.frame.datasets
    }
    if not set(model_rosters) <= declared_datasets:
        raise ValueError("Scenario model roster contains a foreign dataset")
    samples = {
        f"neotoma:sample:{sample}": (site, unit, dataset)
        for site, unit, dataset, sample in prepared.frame.samples
    }
    claims: dict[tuple[int, int, int], list[dict[str, Any]]] = defaultdict(list)
    seen_claims = set()
    for sample_id, rows in source["ages"].items():
        if sample_id not in samples:
            raise ValueError("Scenario claim has a foreign sample owner")
        owner = samples[sample_id]
        for row in rows:
            claim_id = row.get("chronology_claim_id")
            payload = row.get("source_payload")
            site, unit, dataset = owner
            if (
                not isinstance(claim_id, str)
                or not claim_id
                or claim_id in seen_claims
                or row.get("subject_id") != sample_id
                or row.get("site_id") != f"neotoma:site:{site}"
                or row.get("collection_unit_id") != f"neotoma:collection-unit:{unit}"
                or row.get("dataset_id") != f"neotoma:dataset:{dataset}"
                or row.get("country_code") != dict(prepared.frame.sites)[site]
                or not isinstance(payload, dict)
            ):
                raise ValueError("Scenario claim is repeated or has a foreign owner")
            seen_claims.add(claim_id)
            native_model = payload.get("chronologyid")
            normalized = row.get("chronology_id")
            if normalized is not None and (
                type(native_model) is not int
                or native_model < 1
                or normalized != f"neotoma:chronology:{unit}:{native_model}"
            ):
                raise ValueError("Scenario claim has a foreign normalized model")
            claims[owner].append({**row, "sample_id": sample_id})
    alternatives = []
    windows = []
    missing_point_claims = []
    for site, unit, dataset in prepared.frame.datasets:
        name = f"neotoma:dataset:{dataset}"
        roster = model_rosters.get(name)
        models: dict[int, dict[str, Any] | None] = {}
        unidentified: list[tuple[str, dict[str, Any]]] = []
        header_status = "source_model_roster_unavailable"
        if roster is not None:
            if name not in source["authorities"] or name in source["refusals"]:
                raise ValueError(
                    "Scenario model roster contradicts its source-use status"
                )
            if any(
                type(roster.get(key)) is not int
                for key in ("site_id", "collection_unit_id", "dataset_id")
            ) or (
                roster["site_id"],
                roster["collection_unit_id"],
                roster["dataset_id"],
            ) != (site, unit, dataset):
                raise ValueError("Scenario model roster has a foreign native owner")
            field = roster["chronologies"]
            if (
                not isinstance(field, dict)
                or type(field.get("present")) is not bool
                or "value" not in field
            ):
                raise ValueError("Scenario model presence is invalid")
            header_status = (
                "source_model_field_omitted"
                if not field["present"]
                else "source_model_field_explicit_null"
                if field["value"] is None
                else "source_model_field_unusable"
            )
            if field["present"] is True and isinstance(field["value"], list):
                header_status = "reported_source_models_unselected"
                for ordinal, wrapper in enumerate(field["value"]):
                    model = (
                        wrapper.get("chronology") if isinstance(wrapper, dict) else None
                    )
                    if not isinstance(model, dict):
                        raise ValueError(
                            "Scenario model payload is not a native chronology wrapper"
                        )
                    identity = (
                        model.get("chronologyid") if isinstance(model, dict) else None
                    )
                    if identity is None:
                        # This identifies an authorized source row occurrence;
                        # it never supplies the missing native model identity.
                        header_occurrence = f"{ordinal}:{sha256(native_json_text(wrapper).encode()).hexdigest()}"
                        unidentified.append((header_occurrence, model))
                        continue
                    if type(identity) is not int or identity < 1 or identity in models:
                        raise ValueError(
                            "Scenario model identity is invalid or repeated"
                        )
                    models[identity] = model
        owned = claims[(site, unit, dataset)]
        for claim in owned:
            native_model = claim["source_payload"].get("chronologyid")
            if (
                type(native_model) is int
                and native_model > 0
                and native_model not in models
            ):
                models[native_model] = None
            elif type(native_model) is not int or native_model < 1:
                missing_point_claims.append(
                    {
                        "scenario_id": None,
                        "sample_id": claim["sample_id"],
                        "chronology_claim_id": claim["chronology_claim_id"],
                        "status": "native_source_chronology_identity_unavailable;native_depth_retained",
                    }
                )
        choices: list[tuple[int | None, str | None, dict[str, Any] | None]] = [
            (identity, None, models[identity]) for identity in sorted(models)
        ]
        choices.extend(
            (None, occurrence, payload) for occurrence, payload in unidentified
        )
        if not choices:
            choices = [(None, None, None)]
        for model, occurrence, header in choices:
            selected = [
                claim
                for claim in owned
                if type(claim["source_payload"].get("chronologyid")) is int
                and claim["source_payload"]["chronologyid"] == model
            ]
            scenario_id = (
                f"neotoma:dataset:{dataset}/source-header-occurrence:{occurrence}"
                if occurrence is not None
                else f"neotoma:dataset:{dataset}/source-chronology:{model}"
                if model is not None
                else f"neotoma:dataset:{dataset}/unavailable-source-chronology"
            )
            alternatives.append(
                {
                    "scenario_id": scenario_id,
                    "site_id": site,
                    "collection_unit_id": unit,
                    "dataset_id": dataset,
                    "native_chronology_id": model,
                    "source_header_occurrence_id": occurrence,
                    "model_header_status": "source_header_without_native_identifier"
                    if occurrence is not None
                    else header_status
                    if model is None or models[model] is not None
                    else "source_claim_model_with_unreported_header",
                    "model_header": header,
                    "chronology_admission": "not_selected_or_scientifically_approved",
                    "source_claim_count": len(selected),
                    "chronology_use_status": "permitted"
                    if name in source["authorities"]
                    else "not_materialized",
                    "source_refusal": source["refusals"].get(name),
                }
            )
            assigned: dict[int, list[dict[str, Any]]] = defaultdict(list)
            for claim in selected:
                index = source_window(claim["source_payload"])
                if index is None:
                    missing_point_claims.append(
                        {
                            "scenario_id": scenario_id,
                            "sample_id": claim["sample_id"],
                            "chronology_claim_id": claim["chronology_claim_id"],
                            "status": "source_point_outside_comparable_window_policy;native_depth_retained",
                        }
                    )
                else:
                    assigned[index].append(claim)
            for index, window in enumerate(source_windows()):
                support = assigned[index]
                windows.append(
                    {
                        "scenario_id": scenario_id,
                        "site_id": site,
                        "collection_unit_id": unit,
                        "dataset_id": dataset,
                        "native_chronology_id": model,
                        "source_header_occurrence_id": occurrence,
                        "window": window,
                        "source_sample_ids": sorted(
                            {claim["sample_id"] for claim in support}
                        ),
                        "source_claim_ids": sorted(
                            claim["chronology_claim_id"] for claim in support
                        ),
                        "point_support": "conditional_unselected_source_points"
                        if support
                        else "no_assigned_comparable_source_point;not_a_measured_zero",
                        "window_duration": None,
                        "pooling_admission": "unestablished",
                        "residual_status": "not_defined_without_an_approved_partition_and_denominator",
                        "residual_value": None,
                        "quantity_status": dict.fromkeys(
                            QUANTITIES,
                            "unavailable_unreviewed_taxonomy_denominator_chronology_and_model_inputs",
                        ),
                        "method_status": dict.fromkeys(
                            METHODS, "not_run_unqualified_scientific_request"
                        ),
                    }
                )
    return {
        "chronology_alternatives": alternatives,
        "profile_windows": windows,
        "unassigned_claims": missing_point_claims,
        "source_claim_count": len(seen_claims),
        "scope": "authorized_source_alternatives_and_conditional_point_labels;no_model_selection_or_new_fit",
    }
