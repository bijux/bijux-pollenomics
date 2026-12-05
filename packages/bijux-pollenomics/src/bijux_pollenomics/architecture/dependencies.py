"""Audit eager cycles and static distribution import boundaries."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from importlib.util import resolve_name
import os
from pathlib import Path
import tomllib

from .workspace_metadata import (
    _physical,
    ownerships,
    project_members,
    validate_source_members,
)

__all__ = [
    "DistributionImportViolation",
    "ImportCycle",
    "distribution_role_edge_allowed",
    "find_forbidden_distribution_imports",
    "assert_acyclic_package_imports",
    "find_package_import_cycles",
]


_DISTRIBUTION_ROLE_EDGES = {
    "host": frozenset(),
    "engine": frozenset(),
    "developer": frozenset({"host", "engine"}),
    "alias": frozenset({"host"}),
}


def distribution_role_edge_allowed(source_role: str, target_role: str) -> bool:
    """Return whether a cross-distribution edge is allowed by role."""
    if (
        source_role not in _DISTRIBUTION_ROLE_EDGES
        or target_role not in _DISTRIBUTION_ROLE_EDGES
    ):
        raise ValueError(f"unknown distribution role: {source_role} -> {target_role}")
    return target_role in _DISTRIBUTION_ROLE_EDGES[source_role]


@dataclass(frozen=True, order=True)
class DistributionImportViolation:
    """A literal Python import crosses a forbidden distribution boundary."""

    source_path: str
    line: int
    importer: str
    importee: str
    source_distribution: str
    target_distribution: str


def find_forbidden_distribution_imports(
    repository: Path,
) -> tuple[DistributionImportViolation, ...]:
    """Audit literal imports, including deferred imports; dynamic imports are outside scope."""
    root = repository.absolute()
    raw = _physical(root / "pyproject.toml")
    members = project_members(raw)
    validate_source_members(root, members)
    projects = {
        name: _physical(root / "packages" / name / "pyproject.toml") for name in members
    }
    contracts = ownerships(raw, projects.__getitem__)
    for item in contracts:
        name = item["distribution_name"]
        project = tomllib.loads(projects[name].decode("utf-8"))
        try:
            wheel = project["tool"]["hatch"]["build"]["targets"]["wheel"]
        except (KeyError, TypeError) as error:
            raise ValueError(f"wheel import roots are not declared: {name}") from error
        if not isinstance(wheel, dict) or wheel.get("packages") != [
            "src/" + item["owner_package"]
        ]:
            raise ValueError(f"wheel import roots differ from workspace: {name}")
    by_module = {item["owner_package"]: item for item in contracts}
    violations: list[DistributionImportViolation] = []

    def refuse_walk_error(error: OSError) -> None:
        raise error

    for owner in contracts:
        base = (
            root
            / "packages"
            / owner["distribution_name"]
            / "src"
            / owner["owner_package"]
        )
        _physical(base / "__init__.py")
        for directory, subdirectories, filenames in os.walk(
            base, followlinks=False, onerror=refuse_walk_error
        ):
            parent = Path(directory)
            subdirectories.sort()
            for name in subdirectories:
                if (parent / name).is_symlink():
                    raise ValueError(f"symbolic source directory: {parent / name}")
            subdirectories[:] = [
                name for name in subdirectories if name != "__pycache__"
            ]
            for filename in sorted(filenames):
                if not filename.endswith(".py"):
                    continue
                path = parent / filename
                tree = ast.parse(_physical(path), filename=str(path))
                importer = _module_name(base, path)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        names = tuple(alias.name for alias in node.names)
                    elif (
                        isinstance(node, ast.ImportFrom)
                        and node.level == 0
                        and node.module
                    ):
                        names = (node.module,)
                    else:
                        continue
                    for name in names:
                        target = by_module.get(name.partition(".")[0])
                        if (
                            target is None
                            or target["role"] == owner["role"]
                            or distribution_role_edge_allowed(
                                owner["role"], target["role"]
                            )
                        ):
                            continue
                        violations.append(
                            DistributionImportViolation(
                                path.relative_to(root).as_posix(),
                                node.lineno,
                                importer,
                                name,
                                owner["distribution_name"],
                                target["distribution_name"],
                            )
                        )
    return tuple(sorted(violations))


@dataclass(frozen=True, order=True)
class ImportCycle:
    """One strongly connected set of eager package imports."""

    modules: tuple[str, ...]

    def as_record(self) -> dict[str, list[str]]:
        """Return a serialization-safe cycle record."""
        return {"modules": list(self.modules)}


def find_package_import_cycles(source_root: Path) -> tuple[ImportCycle, ...]:
    """Find cycles formed by imports executed during module initialization."""
    source = source_root.resolve()
    if not source.is_dir():
        raise ValueError(f"source root is not a directory: {source}")
    module_paths = {
        _module_name(source, path): path
        for path in source.rglob("*.py")
        if "__pycache__" not in path.parts
    }
    module_names = frozenset(module_paths)
    dependencies = {
        module_name: _eager_dependencies(
            path,
            module_name=module_name,
            module_names=module_names,
        )
        for module_name, path in module_paths.items()
    }
    components = _strongly_connected_components(dependencies)
    return tuple(
        ImportCycle(tuple(sorted(component)))
        for component in sorted(components, key=lambda value: tuple(sorted(value)))
        if len(component) > 1
    )


def assert_acyclic_package_imports(source_root: Path) -> None:
    """Raise with all initialization-time import cycles."""
    cycles = find_package_import_cycles(source_root)
    if not cycles:
        return
    detail = "\n".join("- " + " -> ".join(cycle.modules) for cycle in cycles)
    raise ValueError(f"eager package import cycles:\n{detail}")


def _eager_dependencies(
    path: Path,
    *,
    module_name: str,
    module_names: frozenset[str],
) -> frozenset[str]:
    syntax_tree = ast.parse(
        path.read_text(encoding="utf-8"),
        filename=path.as_posix(),
    )
    package_name = (
        module_name if path.name == "__init__.py" else module_name.rpartition(".")[0]
    )
    dependencies: set[str] = set()
    for node in _module_initialization_imports(syntax_tree):
        for dependency in _import_targets(
            node, package_name=package_name, module_names=module_names
        ):
            if dependency != module_name:
                dependencies.add(dependency)
    return frozenset(dependencies)


def _module_initialization_imports(
    tree: ast.Module,
) -> tuple[ast.Import | ast.ImportFrom, ...]:
    imports: list[ast.Import | ast.ImportFrom] = []

    def inspect_statements(statements: list[ast.stmt]) -> None:
        for statement in statements:
            if isinstance(statement, (ast.Import, ast.ImportFrom)):
                imports.append(statement)
                continue
            if isinstance(statement, ast.ClassDef):
                inspect_statements(statement.body)
                continue
            if isinstance(statement, ast.If):
                if _is_type_checking_guard(statement.test):
                    continue
                inspect_statements(statement.body)
                inspect_statements(statement.orelse)
                continue
            if isinstance(statement, (ast.For, ast.AsyncFor, ast.While)):
                inspect_statements(statement.body)
                inspect_statements(statement.orelse)
                continue
            if isinstance(statement, (ast.Try, ast.TryStar)):
                inspect_statements(statement.body)
                for handler in statement.handlers:
                    inspect_statements(handler.body)
                inspect_statements(statement.orelse)
                inspect_statements(statement.finalbody)
                continue
            if isinstance(statement, (ast.With, ast.AsyncWith)):
                inspect_statements(statement.body)
                continue
            if isinstance(statement, ast.Match):
                for case in statement.cases:
                    inspect_statements(case.body)

    inspect_statements(tree.body)
    return tuple(imports)


def _is_type_checking_guard(expression: ast.expr) -> bool:
    return (
        isinstance(expression, ast.Name)
        and expression.id == "TYPE_CHECKING"
        or isinstance(expression, ast.Attribute)
        and expression.attr == "TYPE_CHECKING"
    )


def _import_targets(
    node: ast.Import | ast.ImportFrom,
    *,
    package_name: str,
    module_names: frozenset[str],
) -> tuple[str, ...]:
    if isinstance(node, ast.Import):
        return tuple(alias.name for alias in node.names if alias.name in module_names)
    if node.level:
        try:
            base = resolve_name("." * node.level + (node.module or ""), package_name)
        except ImportError:
            return ()
    else:
        base = node.module or ""
    # An explicit module must exist as named. In particular, a missing
    # optional generated module is not an attribute of its nearest package.
    # Keep explicit-base dependencies even if an imported attribute shares
    # its name with a child file: the package may already define that value.
    if node.module:
        return (base,) if base in module_names else ()
    # In "from . import name", name may instead be a package attribute.
    targets: set[str] = set()
    for alias in node.names:
        child = f"{base}.{alias.name}"
        if alias.name != "*" and child in module_names:
            targets.add(child)
        elif base in module_names:
            targets.add(base)
    return tuple(sorted(targets))


def _strongly_connected_components(
    dependencies: dict[str, frozenset[str]],
) -> tuple[frozenset[str], ...]:
    indices: dict[str, int] = {}
    low_links: dict[str, int] = {}
    stack: list[str] = []
    active: set[str] = set()
    components: list[frozenset[str]] = []

    def visit(module: str) -> None:
        indices[module] = len(indices)
        low_links[module] = indices[module]
        stack.append(module)
        active.add(module)
        for dependency in sorted(dependencies[module]):
            if dependency not in indices:
                visit(dependency)
                low_links[module] = min(low_links[module], low_links[dependency])
            elif dependency in active:
                low_links[module] = min(low_links[module], indices[dependency])
        if low_links[module] != indices[module]:
            return
        component: set[str] = set()
        while stack:
            dependency = stack.pop()
            active.remove(dependency)
            component.add(dependency)
            if dependency == module:
                break
        components.append(frozenset(component))

    for module in sorted(dependencies):
        if module not in indices:
            visit(module)
    return tuple(components)


def _module_name(source_root: Path, path: Path) -> str:
    relative_parts = list(path.relative_to(source_root).with_suffix("").parts)
    if relative_parts[-1] == "__init__":
        relative_parts.pop()
    return ".".join((source_root.name, *relative_parts))
