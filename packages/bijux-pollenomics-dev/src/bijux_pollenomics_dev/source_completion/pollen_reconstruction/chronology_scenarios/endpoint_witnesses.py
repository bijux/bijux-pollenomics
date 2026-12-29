"""Trace endpoint support to complete source-model membership rosters."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from itertools import combinations
from typing import Any


def endpoint_witnesses(
    decisions: Sequence[Mapping[str, Any]],
    memberships: Sequence[Mapping[str, Any]],
    registered_samples: Sequence[Mapping[str, Any]],
    source_profiles: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Retain every model's source points without selecting an alternative.

    Absence means no comparable source point was found under the declared point
    rule, not that a taxon was absent or an age interval lacked support.
    """
    roster: dict[str, set[str]] = defaultdict(set)
    registered_owners: dict[str, tuple[str, str, str]] = {}
    seen_samples: set[str] = set()
    for sample in registered_samples:
        dataset, sid = sample["dataset_id"], sample["sample_id"]
        identity = (
            sample["site_id"],
            sample["collection_unit_id"],
            sample["country_code"],
        )
        if not all(
            isinstance(value, str) and value for value in (dataset, sid, *identity)
        ):
            raise ValueError("Endpoint register identities must be complete")
        if sid in seen_samples or (
            dataset in registered_owners and registered_owners[dataset] != identity
        ):
            raise ValueError(
                "Endpoint register has repeated or inconsistent sample owners"
            )
        seen_samples.add(sid)
        registered_owners[dataset] = identity
        roster[dataset].add(sid)
    grouped: dict[tuple[str, str], list[Mapping[str, Any]]] = defaultdict(list)
    for row in memberships:
        grouped[(row["dataset_id"], row["chronology_id"])].append(row)
    profiles: list[dict[str, Any]] = []
    outcomes: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for decision in sorted(
        decisions, key=lambda row: (row["dataset_id"], row.get("chronology_id") or "")
    ):
        dataset, model = decision["dataset_id"], decision.get("chronology_id")
        owner = {
            key: decision[key]
            for key in ("dataset_id", "site_id", "collection_unit_id")
        }
        if (
            dataset not in registered_owners
            or (owner["site_id"], owner["collection_unit_id"])
            != registered_owners[dataset][:2]
        ):
            raise ValueError("Endpoint model differs from its registered site or unit")
        owner["country_code"] = registered_owners[dataset][2]
        if decision["source_sample_count"] != len(roster[dataset]):
            raise ValueError("Endpoint model sample count differs from its register")
        if model is None:
            outcomes.append(
                {
                    **owner,
                    "status": "model_unavailable",
                    "reason": decision.get("reason") or decision["status"],
                }
            )
            continue
        if not isinstance(model, str) or not model:
            raise ValueError("Endpoint model identity is invalid")
        key = (dataset, model)
        unit = owner["collection_unit_id"]
        if unit.startswith("neotoma:collection-unit:"):
            prefix = unit.replace("collection-unit:", "chronology:") + ":"
            suffix = model.removeprefix(prefix)
            if (
                not model.startswith(prefix)
                or not suffix.isascii()
                or not suffix.isdecimal()
                or suffix.startswith("0")
            ):
                raise ValueError(
                    "Endpoint model differs from its registered collection unit or native identifier"
                )
        if key in seen:
            raise ValueError("Endpoint witness repeats a dataset and model")
        seen.add(key)
        rows = grouped.pop(key, [])
        if any(
            any(
                row[name] != owner[name]
                for name in ("dataset_id", "site_id", "collection_unit_id")
            )
            for row in rows
        ):
            raise ValueError("Endpoint witness membership has a different native owner")
        sample_ids = [row["sample_id"] for row in rows]
        if (
            len(set(sample_ids)) != len(sample_ids)
            or set(sample_ids) != roster[dataset]
        ):
            raise ValueError("Endpoint witness model sample roster differs")
        available = decision["status"] == "conditional_unreviewed_source_model"
        for row in rows:
            window = row["window"]
            if (
                (
                    window is not None
                    and (type(window) is not int or not 0 <= window < 25)
                )
                or (window is not None) != (row["status"] == "source_point_window")
                or (not available and window is not None)
                or not isinstance(row["chronology_claim_ids"], list)
            ):
                raise ValueError("Endpoint witness source membership is inconsistent")
        source = [
            {
                key: row[key]
                for key in (
                    "sample_id",
                    "chronology_claim_ids",
                    "source_age_value",
                    "source_age_type",
                    "window",
                    "status",
                )
            }
            for row in sorted(rows, key=lambda value: value["sample_id"])
        ]
        for endpoint, ordinal in (("younger", 0), ("older", 1)):
            selected = [row["sample_id"] for row in source if row["window"] == ordinal]
            profiles.append(
                {
                    **owner,
                    "chronology_id": model,
                    "endpoint": endpoint,
                    "status": "source_point_support"
                    if available and selected
                    else "no_comparable_source_point"
                    if available
                    else "model_withheld",
                    "supporting_sample_ids": selected if available else None,
                    "membership_witnesses": source,
                    "scope": "unweighted_source_point_memberships_not_an_admitted_chronology_or_taxon_absence",
                }
            )
    if grouped:
        raise ValueError("Endpoint witness has memberships without a model owner")
    if {row["dataset_id"] for row in decisions} != set(roster):
        raise ValueError("Endpoint model outcomes do not cover registered datasets")
    profile_index = {
        (row["dataset_id"], row["chronology_id"], row["endpoint"]): row
        for row in profiles
    }
    seen_profiles: set[tuple[str, str]] = set()
    for source_profile in source_profiles:
        key = (source_profile["dataset_id"], source_profile["chronology_id"])
        if key in seen_profiles:
            raise ValueError("Endpoint source profile is repeated")
        seen_profiles.add(key)
        for endpoint in ("younger", "older"):
            witness = profile_index.get((*key, endpoint))
            if (
                witness is None
                or witness["status"] == "model_withheld"
                or witness["country_code"] != "SE"
                or witness["site_id"] != source_profile["site_id"]
                or (
                    "collection_unit_id" in source_profile
                    and witness["collection_unit_id"]
                    != source_profile["collection_unit_id"]
                )
                or witness["supporting_sample_ids"]
                != sorted(source_profile[f"{endpoint}_sample_ids"])
            ):
                raise ValueError(
                    "Endpoint source profile differs from model membership"
                )
    by_endpoint: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in profiles:
        by_endpoint[(row["dataset_id"], row["endpoint"])].append(row)
    transitions = []
    for (_dataset, _endpoint), endpoint_rows in sorted(by_endpoint.items()):
        for first, second in combinations(
            sorted(endpoint_rows, key=lambda row: row["chronology_id"]), 2
        ):
            states = (first["status"], second["status"])
            status = (
                "comparison_withheld"
                if "model_withheld" in states
                else "support_only_first"
                if states == ("source_point_support", "no_comparable_source_point")
                else "support_only_second"
                if states == ("no_comparable_source_point", "source_point_support")
                else "support_in_both"
                if states == ("source_point_support", "source_point_support")
                else "no_source_point_support_in_either"
            )
            transitions.append(
                {
                    "dataset_id": first["dataset_id"],
                    "site_id": first["site_id"],
                    "collection_unit_id": first["collection_unit_id"],
                    "country_code": first["country_code"],
                    "endpoint": first["endpoint"],
                    "first_chronology_id": first["chronology_id"],
                    "second_chronology_id": second["chronology_id"],
                    "status": status,
                    "first_supporting_samples": first["supporting_sample_ids"],
                    "second_supporting_samples": second["supporting_sample_ids"],
                    "selection": "unresolved",
                    "scope": "conditional_source_points_not_model_choice_or_taxon_absence",
                }
            )
    return {
        "profiles": profiles,
        "transitions": transitions,
        "model_outcomes": outcomes,
    }
