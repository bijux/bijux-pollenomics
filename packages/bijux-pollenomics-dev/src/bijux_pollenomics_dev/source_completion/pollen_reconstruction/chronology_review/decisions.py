"""Describe source-owned model choices without choosing or combining their ages."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from itertools import combinations
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    age_temporal_posture,
    finite_number,
)

from ..observed_profiles.chronology_claims import ambiguous_model_claims
from ..observed_profiles.endpoints import EDGES, source_window
from .source import COMPARISON_DATASETS, SourceReview


def _sample_membership(
    sample: str, source: dict[str, Any], model_id: str
) -> dict[str, Any]:
    claims = sorted(
        (claim for claim in source["claims"] if claim["chronology_id"] == model_id),
        key=lambda claim: claim["chronology_claim_id"],
    )
    payload = claims[0]["source_payload"] if len(claims) == 1 else {}
    point = finite_number(payload.get("age"))
    posture = age_temporal_posture(payload) if payload else {}
    comparable = posture.get("comparability_status") == "comparable"
    window = source_window(payload) if comparable else None
    if not claims:
        status = "model_age_unreported"
    elif ambiguous_model_claims(claims):
        status = "ambiguous_sample_model_age"
    elif window is not None:
        status = "conditional_source_point_window"
    elif comparable and point is not None:
        status = "source_point_outside_declared_windows"
    else:
        status = str(posture.get("reason_code") or "source_point_unavailable")
    return {
        "sample_id": sample,
        "age_field_present": source["ages_present"],
        "age_field_explicit_null": source["ages_null"],
        "claim_ids": [claim["chronology_claim_id"] for claim in claims],
        "source_age": point,
        "source_age_type": payload.get("agetype"),
        "source_younger_bound": payload.get("ageyounger"),
        "source_older_bound": payload.get("ageolder"),
        "window": window,
        "historical_point_slot": (
            "at_or_above_11700_bp"
            if comparable and point is not None and point >= EDGES[-1]
            else window
        ),
        "status": status,
    }


def _model_profile(
    native: Mapping[str, Any], unit: str, source: dict[str, Any]
) -> dict[str, Any]:
    native_id = native.get("chronologyid")
    if type(native_id) is not int or native_id < 1:
        raise ValueError("Chronology profile needs a positive native model identifier")
    model_id = f"{unit.replace('collection-unit:', 'chronology:')}:{native_id}"
    details = native.get("chronology")
    details = details if isinstance(details, Mapping) else {}
    members = [
        _sample_membership(sample, record, model_id)
        for sample, record in sorted(source["samples"].items())
    ]
    ambiguous = any(row["status"] == "ambiguous_sample_model_age" for row in members)
    observed = [row for row in members if row["window"] is not None]
    status = (
        "ambiguous_whole_model"
        if ambiguous
        else "conditional_source_point_model"
        if observed
        else "no_comparable_point_in_declared_windows"
        if any(row["claim_ids"] for row in members)
        else "source_model_without_sample_claims"
    )
    endpoints = {
        name: [row["sample_id"] for row in observed if row["window"] == window]
        if status == "conditional_source_point_model"
        else None
        for name, window in (("younger", 0), ("older", 1))
    }
    controls = native.get("chroncontrols")
    return {
        "chronology_id": model_id,
        "native_model_name": details.get("chronologyname"),
        "native_model_age_type": details.get("modelagetype"),
        "native_model_default_flag": details.get("isdefault")
        if type(details.get("isdefault")) is bool
        else None,
        "control_count": len(controls) if isinstance(controls, list) else None,
        "control_status": "reported_list"
        if isinstance(controls, list)
        else "omitted"
        if "chroncontrols" not in native
        else "null_or_invalid",
        "memberships": members,
        "endpoints": endpoints,
        "source_sample_count": len(members),
        "conditional_window_sample_count": len(observed) if not ambiguous else None,
        "status": status,
        "selection": "unresolved",
    }


def compatible_models(
    models: Sequence[dict[str, Any]], assignment: Mapping[str, int]
) -> tuple[str, ...]:
    """Find whole models that realize every stated sample-window assignment."""
    matched = []
    for model in models:
        if model["status"] != "conditional_source_point_model":
            continue
        actual = {row["sample_id"]: row["window"] for row in model["memberships"]}
        if all(actual.get(sample) == slot for sample, slot in assignment.items()):
            matched.append(model["chronology_id"])
    return tuple(sorted(matched))


def _mixed_witness(models: Sequence[dict[str, Any]]) -> dict[str, Any] | None:
    for first, second in combinations(models, 2):
        maps = [
            {
                row["sample_id"]: row["window"]
                for row in model["memberships"]
                if row["window"] is not None
            }
            for model in (first, second)
        ]
        left, right = maps
        switches = sorted(
            sample
            for sample in left.keys() & right.keys()
            if {left[sample], right[sample]} == {0, 1}
        )
        for a, b in combinations(switches, 2):
            mixed = {a: left[a], b: right[b]}
            if compatible_models(models, mixed):
                continue
            return {
                "sample_ids": [a, b],
                "whole_model_assignments": [
                    {
                        "chronology_id": model["chronology_id"],
                        "sample_windows": {a: values[a], b: values[b]},
                    }
                    for model, values in ((first, left), (second, right))
                ],
                "unattainable_mixed_assignment": mixed,
            }
    return None


def _common_support(models: Sequence[dict[str, Any]]) -> dict[str, Any]:
    admissible = [
        model for model in models if model["status"] == "conditional_source_point_model"
    ]
    common = {
        name: sorted(
            set.intersection(*(set(model["endpoints"][name]) for model in admissible))
        )
        if admissible
        else None
        for name in ("younger", "older")
    }
    paired = [model for model in admissible if all(model["endpoints"].values())]
    both_supported = len(paired) == len(admissible) and bool(admissible)
    return {
        "conditional_model_ids": [model["chronology_id"] for model in admissible],
        "excluded_model_ids": [
            model["chronology_id"] for model in models if model not in admissible
        ],
        "models_supporting_both_windows": [model["chronology_id"] for model in paired],
        "every_conditional_model_supports_both": both_supported if admissible else None,
        "common_endpoint_sample_ids": common,
        "common_support_in_both": all(common.values()) if admissible else None,
        "mixed_model_witness": _mixed_witness(admissible),
    }


def _historical_switches(
    dataset: dict[str, Any], candidates: set[str]
) -> list[dict[str, Any]]:
    """Reapply the retained candidate-screen and point-slot comparison rules."""
    by_sample: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    for model in dataset["models"]:
        if model["status"] == "ambiguous_whole_model":
            continue
        for row in model["memberships"]:
            if (
                row["sample_id"] in candidates
                and row["historical_point_slot"] is not None
            ):
                by_sample[row["sample_id"]].append((model["chronology_id"], row))
    switches = []
    for sample, options in sorted(by_sample.items()):
        for (m1, p1), (m2, p2) in combinations(options, 2):
            ages = [p1["source_age"], p2["source_age"]]
            domains = [100 <= value < 7700 for value in ages]
            slots = [p1["historical_point_slot"], p2["historical_point_slot"]]
            switches.append(
                {
                    "sample_id": sample,
                    "site_id": dataset["site_id"],
                    "collection_unit_id": dataset["collection_unit_id"],
                    "dataset_id": dataset["dataset_id"],
                    "chronology_ids": [m1, m2],
                    "claim_ids": [p1["claim_ids"], p2["claim_ids"]],
                    "source_age_values": ages,
                    "historical_point_slots": slots,
                    "different_slots": slots[0] != slots[1],
                    "within_100_7700_bp": domains,
                    "crosses_catalogue_domain": domains[0] != domains[1],
                }
            )
    return switches


def build_review(source: SourceReview) -> dict[str, Any]:
    """Build decisions from source authority and retain unresolved scientific selection."""
    samples: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen_samples: set[str] = set()
    for sample in source.samples:
        if sample["sample_id"] in seen_samples:
            raise ValueError("Chronology review repeats a native sample owner")
        seen_samples.add(sample["sample_id"])
        samples[sample["dataset_id"]].append(sample)
    if set(samples) != set(source.chronologies):
        raise ValueError("Chronology outcomes differ from registered datasets")
    cohorts = []
    switches = []
    for dataset_id, roster in sorted(samples.items()):
        number = int(dataset_id.removeprefix("neotoma:dataset:"))
        bound = source.chronologies[dataset_id]
        owner = {
            key: roster[0][key]
            for key in ("dataset_id", "site_id", "collection_unit_id")
        }
        if any(
            any(row[key] != value for key, value in owner.items()) for row in roster
        ):
            raise ValueError("Chronology dataset has inconsistent registered owners")
        for key in ("source_owner_disposition", "current_lra_admission_status"):
            if any(row.get(key) != roster[0].get(key) for row in roster):
                raise ValueError(
                    "Chronology dataset has inconsistent source disposition"
                )
        if bound["status"] == "refused" and set(bound) != {"status", "reason"}:
            raise ValueError("A refused chronology must not expose source fields")
        if bound["status"] not in {"permitted", "refused"}:
            raise ValueError("Chronology source outcome is invalid")
        if bound["status"] == "permitted" and set(bound["samples"]) != {
            row["sample_id"] for row in roster
        }:
            raise ValueError("Chronology source sample roster differs")
        header: dict[str, Any] = (
            bound["chronologies"]
            if bound["status"] == "permitted"
            else {"present": False, "value": None}
        )
        wrappers = header["value"]
        if wrappers is not None and not isinstance(wrappers, list):
            raise ValueError(
                "Authorized chronology header roster must be a list or null"
            )
        models: list[dict[str, Any]] = []
        seen: set[int] = set()
        unidentified = 0
        for wrapper in wrappers or []:
            model = wrapper.get("chronology") if isinstance(wrapper, Mapping) else None
            native = model.get("chronologyid") if isinstance(model, Mapping) else None
            if not isinstance(model, Mapping) or type(native) is not int or native < 1:
                unidentified += 1
                continue
            if native in seen:
                raise ValueError(
                    "Authorized chronology repeats a native model identifier"
                )
            seen.add(native)
            models.append(_model_profile(model, owner["collection_unit_id"], bound))
        models.sort(key=lambda model: model["chronology_id"])
        identified_models = {model["chronology_id"] for model in models}
        unbound_claims = sorted(
            (
                {
                    "sample_id": sample,
                    "claim_id": claim["chronology_claim_id"],
                    "chronology_id": claim["chronology_id"],
                    "status": "source_age_without_identified_model",
                }
                for sample, value in bound.get("samples", {}).items()
                for claim in value["claims"]
                if claim["chronology_id"] not in identified_models
            ),
            key=lambda claim: claim["claim_id"],
        )
        dataset = {
            **owner,
            "source_owner_disposition": roster[0].get("source_owner_disposition"),
            "current_lra_admission_status": roster[0].get(
                "current_lra_admission_status"
            ),
            "registered_samples": len(roster),
            "source_status": bound["status"],
            "source_refusal": bound["reason"],
            "source_header_present": header["present"],
            "unidentified_model_headers": unidentified,
            "unbound_age_claims": unbound_claims,
            "models": models,
            "collection_unit_default_reference": "outside_current_authority",
            "joint_age_law": "unavailable",
            "selection": "unresolved",
            "common_support": _common_support(models),
        }
        cohorts.append(dataset)
        if number in COMPARISON_DATASETS:
            switches.extend(
                _historical_switches(
                    dataset,
                    {
                        row["sample_id"]
                        for row in roster
                        if row["screen_status"] == "necessary_candidate"
                    },
                )
            )
    return {
        "datasets": cohorts,
        "switches": switches,
        "counts": {
            "authority_sample_owners": len(source.samples),
            "authority_dataset_outcomes": dict(
                Counter(row["status"] for row in source.chronologies.values())
            ),
            "decision_samples": sum(item["registered_samples"] for item in cohorts),
            "decision_sites": len({item["site_id"] for item in cohorts}),
            "decision_sites_with_a_paired_source_model": len(
                {
                    row["site_id"]
                    for row in cohorts
                    if row["common_support"]["models_supporting_both_windows"]
                }
            ),
            "decision_sites_with_common_endpoint_support": len(
                {
                    row["site_id"]
                    for row in cohorts
                    if row["common_support"]["common_support_in_both"] is True
                }
            ),
            "decision_samples_with_any_conditional_window": len(
                {
                    member["sample_id"]
                    for row in cohorts
                    for model in row["models"]
                    if model["status"] == "conditional_source_point_model"
                    for member in model["memberships"]
                    if member["window"] is not None
                }
            ),
            "decision_datasets": len(cohorts),
            "decision_sequences": len({row["collection_unit_id"] for row in cohorts}),
            "historical_alternative_cases": len(switches),
            "historical_alternative_samples": len(
                {row["sample_id"] for row in switches}
            ),
            "historical_changed_slots": sum(row["different_slots"] for row in switches),
            "historical_catalogue_boundary_crossings": sum(
                row["crosses_catalogue_domain"] for row in switches
            ),
        },
    }
