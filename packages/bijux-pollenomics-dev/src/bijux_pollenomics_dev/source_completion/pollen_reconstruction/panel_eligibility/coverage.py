"""Audit panel support against exact native counts and retained transfer policies."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from ..bokesjon_pilot.window_checks import WINDOWS
from ..landclim_parameters import PARAMETERS, parameter_rows
from ..parameter_reference.sources import (
    BUS_CASE,
    PARAMETER_SHA256,
    REPORT,
    REPORT_SHA256,
    checked_bytes,
    read_transfer,
)
from ..swedish_parameter_transfer.mapping import scenario_input, source_to_parameter_map
from .response_order import compare_order
from .source import DATASET, MODEL, SITE, UNIT, Inputs, read


@dataclass(frozen=True)
class Review:
    """Window summaries and the evidence required to revisit source eligibility."""

    rows: list[dict[str, Any]]
    support: dict[str, Any]


def require_declared_routes(actual: dict[str, str], expected: dict[str, str]) -> None:
    """Compare native source roles even when all numerical outputs are equal."""
    if actual != expected:
        raise ValueError(
            "Panel source-to-parameter routes differ from the declared evidence"
        )


def _source_target_observations(
    owners: list[dict[str, Any]], routes: dict[str, str]
) -> dict[str, Any]:
    """Retain each source owner's observed status for the declared target routes."""
    targets = sorted(set(routes.values()))
    return {
        "target_axis": targets,
        "samples": [
            {
                "sample_id": owner["sample_id"],
                "reported_target_observation_status": scenario_input(
                    {
                        "counts": owner["counts"],
                        "reported_pollen_NISP_sum": owner["reported_nisp"],
                    },
                    routes,
                    targets,
                    sparse_zero_hypothesis=True,
                    mutually_exclusive_partition_hypothesis=True,
                )["reported_target_observation_status"],
            }
            for owner in owners
        ],
        "scope": "Declared source routes only; no implicit-zero or taxonomic-completeness claim.",
    }


def _panel_windows(
    profile: dict[str, Any],
    retained: dict[str, Any],
    names: set[str],
    parameter_names: set[str],
    groups: dict[str, list[dict[str, Any]]],
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    scenario = profile["id"]
    routes = source_to_parameter_map(
        names,
        parameter_names,
        [
            {"source": source, "target": target}
            for source, target in profile["nonliteral_mappings"].items()
        ],
    )
    require_declared_routes(routes, retained["source_to_parameter_map"])
    targets = sorted(set(routes.values()))
    if targets != retained["parameter_taxa"]:
        raise ValueError("Panel target order differs from the retained response")
    historical = {
        (row["younger_cal_bp"], row["older_cal_bp_exclusive"]): row
        for row in retained["results"]
    }
    visited = set()
    rows = []
    for window, younger, older in WINDOWS:
        owners = groups.get(window, [])
        aggregated: Counter[str] = Counter()
        for owner in owners:
            aggregated.update(owner["counts"])
        reported = sum(owner["reported_nisp"] for owner in owners)
        # Aggregate literal inputs only. The historically imposed zeros belong to
        # the conditional projection and never supply a reported native cell.
        qualified = scenario_input(
            {"counts": aggregated, "reported_pollen_NISP_sum": reported},
            routes,
            targets,
            sparse_zero_hypothesis=True,
            mutually_exclusive_partition_hypothesis=True,
        )
        pooled = qualified["counts"]
        mapped = sum(pooled)
        individual = [
            scenario_input(
                {
                    "counts": owner["counts"],
                    "reported_pollen_NISP_sum": owner["reported_nisp"],
                },
                routes,
                targets,
                sparse_zero_hypothesis=True,
                mutually_exclusive_partition_hypothesis=True,
            )
            for owner in owners
        ]
        native_presence = [
            sum(
                row["any_source_label_present_on_parameter_axis"][index]
                for row in individual
            )
            for index in range(len(targets))
        ]
        explicit_zeroes = sum(row["actual_explicit_zero_rows"] for row in individual)
        unavailable_source_cells = sum(
            row["assumed_zero_source_cells"] for row in individual
        )
        original = historical.get((younger, older))
        if bool(owners) != (original is not None):
            raise ValueError(
                "The occupied native window roster differs from the retained panel"
            )
        if original is not None:
            visited.add((younger, older))
            if (
                original["hypothesized_panel_counts"] != [pooled]
                or original["actual_source_target_presence_counts"] != native_presence
                or original["actual_explicit_zero_rows"] != explicit_zeroes
                or original["assumed_zero_source_cells"] != unavailable_source_cells
                or original["native_sample_count"] != len(owners)
                or original["reported_all_pollen_NISP_sum"] != reported
                or original["unparameterized_reported_NISP_sum"] != reported - mapped
            ):
                raise ValueError(
                    "Native panel counts or source denominator differ from retained support"
                )
        missing = [
            target
            for target, has_cell in zip(
                targets,
                qualified["any_source_label_present_on_parameter_axis"],
                strict=True,
            )
            if not has_cell
        ]
        source_roles = [
            {
                "native_name": name,
                "parameter_target": target,
                "owners_reported": [
                    sample["sample_id"] for sample in owners if name in sample["counts"]
                ],
                "owners_unreported": [
                    sample["sample_id"]
                    for sample in owners
                    if name not in sample["counts"]
                ],
            }
            for name, target in sorted(routes.items())
        ]
        strict_pollen_ids = [
            sample["sample_id"]
            for sample in owners
            if all(label in sample["counts"] for label in ("Betula", "Poaceae"))
        ]
        status = (
            "no_source_owner"
            if not owners
            else "proxy_only"
            if scenario == BUS_CASE
            else "conditional_partial"
            if profile["nonliteral_mappings"]
            else "literal_parameter_subpanel"
        )
        rows.append(
            {
                "panel_id": scenario,
                "window_id": window,
                "figure_mark_id": f"{scenario}-{younger}-{older}-cal-bp1950",
                "younger_cal_bp1950": younger,
                "older_cal_bp1950_exclusive": older,
                "source_sample_ids": [sample["sample_id"] for sample in owners],
                "sample_count": len(owners),
                "reported_native_nisp": reported if owners else None,
                "scenario_mapped_nisp": mapped if owners else None,
                "excluded_reported_nisp": reported - mapped if owners else None,
                "target_counts": [
                    {"target": target, "scenario_nisp": count}
                    for target, count in zip(targets, pooled, strict=True)
                ]
                if owners
                else [],
                "excluded_native_labels": [
                    {"native_name": name, "reported_nisp": count}
                    for name, count in sorted(aggregated.items())
                    if name not in routes
                ],
                "targets_without_reported_cells": missing,
                "explicit_zero_cells": explicit_zeroes if owners else None,
                "unreported_mapped_source_cells": unavailable_source_cells
                if owners
                else None,
                "literal_betula_poaceae_sample_ids": strict_pollen_ids,
                "literal_betula_poaceae_status": "source_pair_present"
                if strict_pollen_ids
                else "unavailable",
                "source_roles": source_roles,
                "panel_status": status,
                "open_land_status": "unidentifiable",
                "cereal_status": "unidentifiable",
                "open_land_minus_cereals_status": "unidentifiable",
                "terrestrial_denominator_status": "unqualified",
            }
        )
    if visited != historical.keys():
        raise ValueError("Retained panel includes a window outside the declared domain")
    return rows, routes


def evaluate(
    repository: Path, owners: list[dict[str, Any]], authority: dict[str, Any]
) -> Review:
    """Derive support and fail closed on disagreement with the retained producer."""
    bound = read_transfer(repository)
    report = json.loads(checked_bytes(repository / REPORT, REPORT_SHA256))
    parameters = parameter_rows(
        checked_bytes(repository / PARAMETERS, PARAMETER_SHA256)
    )
    declared = report["scenario_protocol"]
    census = declared["native_source_population"][str(DATASET)]
    if (
        len({sample["sample_id"] for sample in owners}) != len(owners)
        or len(owners) != census["native_samples"]
        or sum(sample["reported_nisp"] for sample in owners)
        != census["all_native_pollen_NISP_sum"]
    ):
        raise ValueError("Retained native Bussjösjön owner census differs")
    if [
        tuple(bounds)
        for bounds in zip(
            report["physical_protocol"]["age_window_edges_cal_bp"][:-1],
            report["physical_protocol"]["age_window_edges_cal_bp"][1:],
            strict=True,
        )
    ] != [tuple(window[1:]) for window in WINDOWS]:
        raise ValueError("Panel windows differ from the maintained calendar grid")
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for owner in owners:
        if owner["window_id"] is not None:
            groups[owner["window_id"]].append(owner)
    names = {name for owner in owners for name in owner["counts"]}
    cases = {
        case["scenario"]: case for case in report["cases"] if case["core"] == "BUS"
    }
    rows = []
    panel_routes = {}
    for profile in declared["profiles"]:
        scenario = profile["id"]
        case = cases[scenario]
        if (
            len(owners) != case["native_samples"]
            or sum(map(len, groups.values())) != case["included_native_samples"]
        ):
            raise ValueError("Panel source selection census differs")
        panel_rows, routes = _panel_windows(
            profile, case, names, set(parameters), groups
        )
        rows.extend(panel_rows)
        panel_routes[scenario] = routes
    return Review(
        rows,
        {
            "source_identity": {
                "site_id": SITE,
                "collection_unit_id": UNIT,
                "dataset_id": DATASET,
                "chronology_id": MODEL,
            },
            "authority": authority,
            "input_identity": bound.input_identity,
            "source_owners": owners,
            "panel_routes": panel_routes,
            "source_target_observations": {
                scenario: _source_target_observations(owners, routes)
                for scenario, routes in panel_routes.items()
            },
            "grouping_order": compare_order(cases[bound.case["scenario"]]),
            "census": {
                "source_owners": len(owners),
                "assigned_owners": sum(map(len, groups.values())),
                "occupied_windows": len(groups),
                "requested_windows": len(WINDOWS),
            },
            "scope": "Private source support audit of historical conditional panels. No chronology selected, no terrestrial pollen denominator, and no inferred ecological open-land or cereal cover.",
        },
    )


def build(repository: Path, inputs: Inputs) -> Review:
    """Use fresh source authority before evaluating the covered panel windows."""
    source = read(inputs)
    return evaluate(repository, source.owners, source.authority)
