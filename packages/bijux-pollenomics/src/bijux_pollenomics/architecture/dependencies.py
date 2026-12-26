"""Audit eager cycles and static distribution import boundaries."""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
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
    witness: tuple[str, ...] = field(default=(), compare=False)

    def as_record(self) -> dict[str, list[str]]:
        """Return a serialization-safe cycle record."""
        return {"modules": list(self.modules)}


def find_package_import_cycles(source_root: Path) -> tuple[ImportCycle, ...]:
    """Find possible cycles among statically identified initialization imports.

    Conditional branches and ambiguous typing guards are conservative, so
    an audit failure may describe a possible cycle that is not executed.
    """
    source = source_root.resolve()
    if not source.is_dir():
        raise ValueError(f"source root is not a directory: {source}")
    module_paths: dict[str, Path] = {}
    for path in sorted(source.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        name = _module_name(source, path)
        if name in module_paths:
            raise ValueError(
                f"ambiguous module identity {name}: {module_paths[name]} and {path}"
            )
        module_paths[name] = path
    module_names = frozenset(module_paths)
    package_bindings = {
        name: _package_bindings(path)
        for name, path in module_paths.items()
        if path.name == "__init__.py"
    }
    dependencies = {
        module_name: _eager_dependencies(
            path,
            module_name=module_name,
            module_names=module_names,
            package_bindings=package_bindings,
        )
        for module_name, path in module_paths.items()
    }
    components = _strongly_connected_components(dependencies)
    return tuple(
        ImportCycle(tuple(sorted(component)), _cycle_witness(component, dependencies))
        for component in sorted(components, key=lambda value: tuple(sorted(value)))
        if len(component) > 1
    )


def assert_acyclic_package_imports(source_root: Path) -> None:
    """Raise with all initialization-time import cycles."""
    cycles = find_package_import_cycles(source_root)
    if not cycles:
        return
    detail = "\n".join("- " + " -> ".join(cycle.witness) for cycle in cycles)
    raise ValueError(f"eager package import cycles:\n{detail}")


def _eager_dependencies(
    path: Path,
    *,
    module_name: str,
    module_names: frozenset[str],
    package_bindings: dict[str, tuple[frozenset[str], bool]],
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
            node,
            package_name=package_name,
            module_names=module_names,
            package_bindings=package_bindings,
        ):
            if dependency != module_name:
                dependencies.add(dependency)
    return frozenset(dependencies)


def _module_initialization_imports(
    tree: ast.Module,
) -> tuple[ast.Import | ast.ImportFrom, ...]:
    imports: list[ast.Import | ast.ImportFrom] = []
    typing_modules, typing_flags = _unshadowed_typing_bindings(tree)

    def inspect_statements(statements: list[ast.stmt]) -> None:
        for statement in statements:
            if isinstance(statement, (ast.Import, ast.ImportFrom)):
                imports.append(statement)
                continue
            if isinstance(statement, ast.ClassDef):
                inspect_statements(statement.body)
                continue
            if isinstance(statement, ast.If):
                if not _is_type_checking_guard(
                    statement.test, typing_modules, typing_flags
                ):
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


def _unshadowed_typing_bindings(
    tree: ast.Module,
) -> tuple[frozenset[str], frozenset[str]]:
    """Find direct typing imports without a syntactic competing binding.

    This is deliberately conservative across scopes and branches: any write
    to a TYPE_CHECKING attribute disables type-only exclusions for the file.
    Dynamic execution, monkeypatches and custom import hooks remain outside
    this audit.
    """
    declarations: list[tuple[ast.alias, str, str]] = []
    for statement in tree.body:
        if isinstance(statement, ast.Import):
            for alias in statement.names:
                if alias.name == "typing":
                    declarations.append((alias, alias.asname or "typing", "module"))
        elif (
            isinstance(statement, ast.ImportFrom)
            and statement.module == "typing"
            and statement.level == 0
        ):
            for alias in statement.names:
                if alias.name == "TYPE_CHECKING":
                    declarations.append((alias, alias.asname or alias.name, "flag"))
    counts: dict[str, int] = {}
    for _, name, _ in declarations:
        counts[name] = counts.get(name, 0) + 1
    candidates = {name for _, name, _ in declarations if counts[name] == 1}
    accepted_alias_ids = {
        id(alias) for alias, name, _ in declarations if name in candidates
    }
    shadowed: set[str] = set()
    unknown_star = False
    typing_flag_mutated = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            shadowed.add(node.id)
        elif isinstance(node, ast.arg):
            shadowed.add(node.arg)
        elif (
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            or isinstance(node, ast.ExceptHandler)
            and node.name
            or isinstance(node, (ast.MatchAs, ast.MatchStar))
            and node.name
        ):
            if node.name is not None:
                shadowed.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            shadowed.add(node.rest)
        elif (
            isinstance(node, ast.Attribute)
            and isinstance(node.ctx, (ast.Store, ast.Del))
            and node.attr == "TYPE_CHECKING"
        ):
            typing_flag_mutated = True
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                if alias.name == "*":
                    unknown_star = True
                elif id(alias) not in accepted_alias_ids:
                    shadowed.add(alias.asname or alias.name.split(".")[0])
    if unknown_star or typing_flag_mutated:
        candidates.clear()
    candidates.difference_update(shadowed)
    modules = frozenset(
        name
        for _, name, kind in declarations
        if name in candidates and kind == "module"
    )
    flags = frozenset(
        name for _, name, kind in declarations if name in candidates and kind == "flag"
    )
    return modules, flags


def _is_type_checking_guard(
    expression: ast.expr, typing_modules: frozenset[str], typing_flags: frozenset[str]
) -> bool:
    return (
        isinstance(expression, ast.Name)
        and expression.id in typing_flags
        or isinstance(expression, ast.Attribute)
        and isinstance(expression.value, ast.Name)
        and expression.value.id in typing_modules
        and expression.attr == "TYPE_CHECKING"
    )


def _package_bindings(path: Path) -> tuple[frozenset[str], bool]:
    """Conservatively identify package attributes that can shadow child imports."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names: set[str] = set()
    dynamic = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            names.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
            if node.name == "__getattr__":
                dynamic = True
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                if alias.name == "*":
                    dynamic = True
                elif not (
                    isinstance(node, ast.ImportFrom)
                    and node.level == 1
                    and node.module is None
                    and (alias.asname is None or alias.asname == alias.name)
                ):
                    names.add(alias.asname or alias.name.split(".")[0])
    return frozenset(names), dynamic


def _import_targets(
    node: ast.Import | ast.ImportFrom,
    *,
    package_name: str,
    module_names: frozenset[str],
    package_bindings: dict[str, tuple[frozenset[str], bool]],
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
    # Explicit bases are preserved; implicit package imports follow the
    # selected child unless a package attribute makes it ambiguous.
    targets: set[str] = {base} if node.module and base in module_names else set()
    # Explicit but absent bases are not attributes of a nearby package.
    if (
        node.module
        and base not in module_names
        and not any(name.startswith(base + ".") for name in module_names)
    ):
        return ()
    names, dynamic = package_bindings.get(base, (frozenset(), False))
    for alias in node.names:
        child = f"{base}.{alias.name}"
        if (
            alias.name != "*"
            and child in module_names
            and not dynamic
            and alias.name not in names
        ):
            targets.add(child)
        elif not node.module and base in module_names:
            targets.add(base)
    return tuple(sorted(targets))


def _strongly_connected_components(
    dependencies: dict[str, frozenset[str]],
) -> tuple[frozenset[str], ...]:
    """Find components iteratively, including graphs deeper than Python's stack."""
    visited: set[str] = set()
    finished: list[str] = []
    for root in sorted(dependencies):
        if root in visited:
            continue
        visited.add(root)
        stack = [(root, iter(sorted(dependencies[root])))]
        while stack:
            node, neighbors = stack[-1]
            neighbor = next(neighbors, None)
            if neighbor is None:
                finished.append(node)
                stack.pop()
            elif neighbor not in visited:
                visited.add(neighbor)
                stack.append((neighbor, iter(sorted(dependencies[neighbor]))))
    reverse: dict[str, set[str]] = {node: set() for node in dependencies}
    for node, outgoing in dependencies.items():
        for neighbor in outgoing:
            reverse[neighbor].add(node)
    visited.clear()
    components: list[frozenset[str]] = []
    for root in reversed(finished):
        if root in visited:
            continue
        component: set[str] = set()
        pending = [root]
        visited.add(root)
        while pending:
            node = pending.pop()
            component.add(node)
            for neighbor in sorted(reverse[node]):
                if neighbor not in visited:
                    visited.add(neighbor)
                    pending.append(neighbor)
        components.append(frozenset(component))
    return tuple(components)


def _cycle_witness(
    component: frozenset[str], dependencies: dict[str, frozenset[str]]
) -> tuple[str, ...]:
    """Return a closed, directed cycle, not an alphabetical component listing."""
    root = min(component)
    visited = {root}
    path = [root]
    stack = [(root, iter(sorted(dependencies[root] & component)))]
    while stack:
        _, neighbors = stack[-1]
        neighbor = next(neighbors, None)
        if neighbor is None:
            stack.pop()
            path.pop()
        elif neighbor == root:
            return (*path, root)
        elif neighbor not in visited:
            visited.add(neighbor)
            path.append(neighbor)
            stack.append((neighbor, iter(sorted(dependencies[neighbor] & component))))
    raise ValueError("strongly connected component has no directed cycle")


def _module_name(source_root: Path, path: Path) -> str:
    relative_parts = list(path.relative_to(source_root).with_suffix("").parts)
    if relative_parts[-1] == "__init__":
        relative_parts.pop()
    return ".".join((source_root.name, *relative_parts))
