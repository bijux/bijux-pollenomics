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
