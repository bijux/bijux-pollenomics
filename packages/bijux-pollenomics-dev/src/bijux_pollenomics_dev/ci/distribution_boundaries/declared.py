"""Audit possible first-party edges in declared hard dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tomllib
from typing import Any

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

from bijux_pollenomics.architecture.dependencies import distribution_role_edge_allowed
from bijux_pollenomics.architecture.workspace_metadata import (
    _physical,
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
    current environment. Unknown extras, external transitive dependencies and
    extras of transitive requirements are not resolved.
    """
    root = repository.absolute()
    raw = _physical(root / "pyproject.toml")
    members = project_members(raw)
    validate_source_members(root, members)
    sources = {
        name: _physical(root / "packages" / name / "pyproject.toml") for name in members
    }
    projects: dict[str, dict[str, Any]] = {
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
    contracts = ownerships(raw, sources.__getitem__)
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
