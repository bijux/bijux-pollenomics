"""Audit possible first-party edges in declared hard dependencies."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
import tomllib
from typing import Any

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import NormalizedName, canonicalize_name

from bijux_pollenomics.architecture.dependencies import distribution_role_edge_allowed
from bijux_pollenomics.architecture.workspace_metadata import (
    _physical,
    distribution_optional_edge_allowed,
    ownerships,
    project_members,
    validate_source_members,
)


@dataclass(frozen=True, order=True)
class DependencyViolation:
    """A declared first-party dependency violates the role boundary."""

    source_distribution: str
    target_distribution: str
    kind: str
    requirement: str
    marker: str
    via_extra: str = ""
    activation_marker: str = ""
    activation_requirements: tuple[str, ...] = ()


def _nested_extra_violations(
    projects: Mapping[NormalizedName, dict[str, Any]],
    owners: Mapping[NormalizedName, dict[str, Any]],
    source_name: str,
    first: Requirement,
    first_extra: str,
    first_child: Requirement,
) -> list[DependencyViolation]:
    """Keep one witness per extra and marker-presence state, without evaluating markers."""
    source_role = owners[canonicalize_name(source_name)]["role"]
    initial_name = canonicalize_name(first.name)
    child_name = canonicalize_name(first_child.name)
    first_group = f"{initial_name}[{first_extra}]"
    seen = {(initial_name, first_extra, first.marker is not None)}
    queue: deque[
        tuple[NormalizedName, NormalizedName, tuple[str, ...], tuple[str, ...], bool]
    ] = deque(
        (
            child_name,
            canonicalize_name(extra),
            (first_group,),
            (str(first), str(first_child)),
            first.marker is not None or first_child.marker is not None,
        )
        for extra in sorted(first_child.extras)
    )
    violations: list[DependencyViolation] = []
    while queue:
        name, extra, prefix, requirements, conditional_path = queue.popleft()
        if (name, extra, conditional_path) in seen:
            continue
        seen.add((name, extra, conditional_path))
        path = (*prefix, f"{name}[{extra}]")
        optional = projects[name].get("optional-dependencies", {})
        if not isinstance(optional, dict):
            raise ValueError(f"invalid optional dependencies: {name}")
        groups = {canonicalize_name(key): value for key, value in optional.items()}
        if len(groups) != len(optional):
            raise ValueError(f"duplicate normalized extra: {name}")
        for requirement in _requirements(groups.get(extra, []), f"{name}[{extra}]"):
            target_name = canonicalize_name(requirement.name)
            target = owners.get(target_name)
            if target is None:
                continue
            chain = (*requirements, str(requirement))
            if not distribution_role_edge_allowed(source_role, target["role"]):
                marker = (
                    str(requirement.marker) if requirement.marker is not None else ""
                )
                conditional = conditional_path or requirement.marker is not None
                violations.append(
                    DependencyViolation(
                        source_name,
                        target_name,
                        "forbidden_conditional_nested_extra_dependency"
                        if conditional
                        else "forbidden_nested_extra_dependency",
                        str(requirement),
                        marker,
                        " -> ".join(path),
                        str(first.marker) if first.marker is not None else "",
                        chain,
                    )
                )
                continue
            queue.extend(
                (
                    target_name,
                    canonicalize_name(child),
                    path,
                    chain,
                    conditional_path or requirement.marker is not None,
                )
                for child in sorted(requirement.extras)
            )
    return violations


def _requirements(values: object, path: str) -> list[Requirement]:
    if not isinstance(values, list) or any(
        not isinstance(value, str) for value in values
    ):
        raise ValueError(f"dependency declarations must be strings: {path}")
    result = []
    for value in values:
        try:
            result.append(Requirement(value))
        except InvalidRequirement as error:
            raise ValueError(
                f"invalid dependency requirement in {path}: {value}"
            ) from error
    return result


def audit_declared_dependencies(repository: Path) -> tuple[DependencyViolation, ...]:
    """Check potential hard and directly activated extra edges across workspace roles.

    Markers are reported as possible, not evaluated for satisfiability or the
    current environment. Nested first-party extras retain one witness for each
    reachable extra and marker-presence state, not an enumeration of all paths.
    Unknown extras and external transitive dependencies remain unresolved.
    """
    root = repository.absolute()
    raw = _physical(root / "pyproject.toml")
    members = project_members(raw)
    validate_source_members(root, members)
    sources = {
        name: _physical(root / "packages" / name / "pyproject.toml") for name in members
    }
    projects: dict[NormalizedName, dict[str, Any]] = {
        canonicalize_name(name): tomllib.loads(content.decode("utf-8"))["project"]
        for name, content in sources.items()
    }
    for name, project in projects.items():
        dynamic = project.get("dynamic", [])
        if not isinstance(dynamic, list) or any(
            not isinstance(field, str) for field in dynamic
        ):
            raise ValueError(f"{name} has invalid dynamic project metadata")
        unknown = sorted(set(dynamic) & {"dependencies", "optional-dependencies"})
        if unknown:
            raise ValueError(
                f"{name} has dynamic dependency metadata: {', '.join(unknown)}"
            )
    contracts = ownerships(raw, sources.__getitem__, enforce_dependency_roles=False)
    owners = {canonicalize_name(row["distribution_name"]): row for row in contracts}
    violations: list[DependencyViolation] = []
    for source_name, owner in owners.items():
        project = projects[source_name]
        path = f"packages/{source_name}/pyproject.toml"
        hard = _requirements(project.get("dependencies", []), path)
        for requirement in hard:
            target_name = canonicalize_name(requirement.name)
            target = owners.get(target_name)
            if target is None:
                continue
            marker = str(requirement.marker) if requirement.marker is not None else ""
            if not distribution_role_edge_allowed(owner["role"], target["role"]):
                violations.append(
                    DependencyViolation(
                        source_name,
                        target_name,
                        "forbidden_conditional_hard_dependency"
                        if marker
                        else "forbidden_hard_dependency",
                        str(requirement),
                        marker,
                    )
                )
                continue
            optional = projects[target_name].get("optional-dependencies", {})
            if not isinstance(optional, dict):
                raise ValueError(f"invalid optional dependencies: {target_name}")
            groups = {
                canonicalize_name(name): value for name, value in optional.items()
            }
            if len(groups) != len(optional):
                raise ValueError(f"duplicate normalized extra: {target_name}")
            for extra in sorted(requirement.extras):
                extra_name = canonicalize_name(extra)
                for extra_requirement in _requirements(
                    groups.get(extra_name, []), f"{target_name}[{extra_name}]"
                ):
                    activated_name = canonicalize_name(extra_requirement.name)
                    activated = owners.get(activated_name)
                    if activated is not None and not distribution_role_edge_allowed(
                        owner["role"], activated["role"]
                    ):
                        violations.append(
                            DependencyViolation(
                                source_name,
                                activated_name,
                                "forbidden_conditional_activated_extra_dependency"
                                if marker or extra_requirement.marker is not None
                                else "forbidden_activated_extra_dependency",
                                str(extra_requirement),
                                str(extra_requirement.marker)
                                if extra_requirement.marker is not None
                                else "",
                                f"{target_name}[{extra_name}]",
                                marker,
                            )
                        )
                    elif activated is not None and extra_requirement.extras:
                        violations.extend(
                            _nested_extra_violations(
                                projects,
                                owners,
                                source_name,
                                requirement,
                                extra_name,
                                extra_requirement,
                            )
                        )
        optional = project.get("optional-dependencies", {})
        if not isinstance(optional, dict):
            raise ValueError(f"invalid optional dependencies: {source_name}")
        for group, values in optional.items():
            for requirement in _requirements(values, f"{path}[{group}]"):
                target_name = canonicalize_name(requirement.name)
                target = owners.get(target_name)
                if target is not None and not distribution_optional_edge_allowed(
                    owner["role"], target["role"], canonicalize_name(group)
                ):
                    violations.append(
                        DependencyViolation(
                            source_name,
                            target_name,
                            "forbidden_optional_dependency",
                            str(requirement),
                            str(requirement.marker) if requirement.marker else "",
                            f"{source_name}[{group}]",
                        )
                    )
        required_roles = {"developer": {"host", "engine"}, "alias": {"host"}}.get(
            owner["role"], set()
        )
        for required_role in required_roles:
            target_name = next(
                name for name, row in owners.items() if row["role"] == required_role
            )
            if not any(
                canonicalize_name(req.name) == target_name and req.marker is None
                for req in hard
            ):
                violations.append(
                    DependencyViolation(
                        source_name,
                        target_name,
                        "missing_unconditional_dependency",
                        "",
                        "",
                    )
                )
    return tuple(sorted(violations))
