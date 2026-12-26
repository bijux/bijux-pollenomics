"""Reconcile shared evidence dependencies without treating them as recovery."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class EvidenceDependency:
    """A declared evidence item and the current status of its source decision."""

    dependency_id: str
    mechanism: str
    status: str
    scientific_owner: str


def describe_dependencies(
    withheld: list[dict[str, Any]], dependencies: list[EvidenceDependency]
) -> tuple[dict[str, Any], ...]:
    """Group declared dependencies and expose other unresolved requirements.

    A common dependency is reported once even when several samples or source
    sites refer to it. Affected source sites are not independent basins. The
    absence of another recorded blocker does not prove recoverability; output
    counts are review support, not successful or scientifically admitted results.
    """
    index: dict[str, EvidenceDependency] = {}
    for item in dependencies:
        if (
            not isinstance(item.dependency_id, str)
            or not item.dependency_id
            or item.dependency_id in index
            or not isinstance(item.mechanism, str)
            or not item.mechanism
            or not isinstance(item.scientific_owner, str)
            or not item.scientific_owner
            or not isinstance(item.status, str)
            or item.status not in {"unresolved", "not_assessed", "resolved"}
        ):
            raise ValueError("Evidence dependency identity or status is invalid")
        index[item.dependency_id] = item
    dependants: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen: set[str] = set()
    for row in withheld:
        sample, site, requirements = (
            row.get("sample_id"),
            row.get("site_id"),
            row.get("required_dependencies"),
        )
        if (
            not isinstance(sample, str)
            or not sample
            or sample in seen
            or not isinstance(site, str)
            or not site
            or not isinstance(requirements, list)
            or not requirements
            or any(not isinstance(item, str) or not item for item in requirements)
            or len(set(requirements)) != len(requirements)
            or not set(requirements) <= index.keys()
        ):
            raise ValueError("Withheld sample dependency declaration is invalid")
        seen.add(sample)
        for dependency in requirements:
            dependants[dependency].append(row)
    if set(index) != set(dependants):
        raise ValueError("Evidence dependency has no recorded dependants")
    result = []
    for identity, dependency in sorted(index.items()):
        rows = dependants[identity]
        other_open = sum(
            any(
                index[other].status != "resolved"
                for other in row["required_dependencies"]
                if other != identity
            )
            for row in rows
        )
        result.append(
            {
                "dependency_id": identity,
                "mechanism": dependency.mechanism,
                "status": dependency.status,
                "scientific_owner": dependency.scientific_owner,
                "affected_source_sites": len({row["site_id"] for row in rows}),
                "affected_samples": len(rows),
                "samples_with_other_unresolved_requirements": other_open,
                "independent_basins": None,
                "acquisition_cost": None,
                "coverage_gain": None,
                "ranking_status": "not_ranked_without_qualified_inputs",
                "recovered_samples": None,
            }
        )
    return tuple(result)


def recorded_dependencies(
    withheld: tuple[dict[str, Any], ...],
) -> tuple[dict[str, Any], ...]:
    """Group observed refusals and separately unassessed scientific prerequisites.

    These identities group source review leads by unit or dataset, not a proven
    single repair, common physical basin, model admission or funding request.
    """
    definitions: dict[str, EvidenceDependency] = {}
    requirements = []
    owners = {
        "age": "https://github.com/bijux/bijux-pollenomics/issues/2115",
        "chronology": "https://github.com/bijux/bijux-pollenomics/issues/2116",
        "window": "https://github.com/bijux/bijux-pollenomics/issues/2117",
        "counts": "https://github.com/bijux/bijux-pollenomics/issues/2133",
        "source": "https://github.com/bijux/bijux-pollenomics/issues/2112",
    }
    for row in withheld:
        sample, site = row.get("sample_id"), row.get("site_id")
        unit, dataset = row.get("collection_unit_id"), row.get("dataset_id")
        reasons, route = row.get("screen_refusal_reasons"), row.get("age_route")
        if (
            any(
                not isinstance(value, str) or not value
                for value in (sample, site, unit, dataset, route)
            )
            or not isinstance(reasons, list)
            or not reasons
        ):
            raise ValueError("Withheld sample lacks a source owner or screen reason")
        selected: list[str] = []
        for reason in reasons:
            if not isinstance(reason, str) or not reason:
                raise ValueError("Screen refusal reason is invalid")
            if reason == "no_sample_owned_comparable_typed_age":
                item = EvidenceDependency(
                    f"age:{unit}:{route}",
                    f"age_screen:{route}",
                    "unresolved",
                    owners["age"],
                )
            elif reason in {
                "no_numeric_count_candidate",
                "no_agreeing_pollen_labelled_count",
            }:
                item = EvidenceDependency(
                    f"count:{dataset}:{reason}", reason, "unresolved", owners["counts"]
                )
            elif reason == "selected_source_owner_not_accepted":
                item = EvidenceDependency(
                    f"owner:{dataset}", reason, "unresolved", owners["source"]
                )
            else:
                item = EvidenceDependency(
                    f"screen:{dataset}:{reason}", reason, "unresolved", owners["age"]
                )
            previous = definitions.setdefault(item.dependency_id, item)
            if previous != item:
                raise ValueError("Conflicting evidence dependency identity")
            selected.append(item.dependency_id)
        for item in (
            EvidenceDependency(
                f"chronology-selection:{unit}",
                "chronology_selection",
                "not_assessed",
                owners["chronology"],
            ),
            EvidenceDependency(
                f"sample-window:{unit}",
                "sample_window_assignment",
                "not_assessed",
                owners["window"],
            ),
            EvidenceDependency(
                f"count-review:{dataset}",
                "pollen_count_balance",
                "not_assessed",
                owners["counts"],
            ),
            EvidenceDependency(
                f"source-use:{dataset}",
                "source_use_rights",
                "not_assessed",
                owners["source"],
            ),
        ):
            previous = definitions.setdefault(item.dependency_id, item)
            if previous != item:
                raise ValueError("Conflicting evidence dependency identity")
            selected.append(item.dependency_id)
        requirements.append(
            {"sample_id": sample, "site_id": site, "required_dependencies": selected}
        )
    return describe_dependencies(requirements, list(definitions.values()))
