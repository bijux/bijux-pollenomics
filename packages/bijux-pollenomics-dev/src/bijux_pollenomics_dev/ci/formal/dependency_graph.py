"""Check the owned Lean proof dependency boundary."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping, Sequence
from pathlib import Path

_COMMANDS = "Pollenomics/Commands/"


def is_command_source(source: str) -> bool:
    """Identify the command namespace root and its descendants."""
    return source == "Pollenomics/Commands.lean" or source.startswith(_COMMANDS)


def owned_dependencies(
    build: Path, proof_sources: set[str], source: str, output: str
) -> list[str]:
    """Resolve Lean's absolute dependency output against owned source and objects."""
    lib = (build / ".lake/build/lib/lean").resolve()
    lines = output.splitlines()
    if not lines or any(not Path(line).is_absolute() for line in lines):
        raise ValueError(f"Invalid Lean dependency output: {source}")
    dependencies = []
    for line in lines:
        obj = Path(line).resolve()
        if not obj.is_relative_to(lib):
            continue
        if obj.suffix != ".olean":
            raise ValueError(f"Invalid owned Lean dependency: {obj}")
        if not obj.is_file():
            raise ValueError(f"Formal dependency object is missing: {obj}")
        relative = obj.relative_to(lib).with_suffix(".lean").as_posix()
        if relative != "Pollenomics.lean" and not relative.startswith("Pollenomics/"):
            continue
        owned_source = build / relative
        if owned_source.is_symlink() or not owned_source.is_file():
            raise ValueError(f"Formal import has no owned source: {relative}")
        if not is_command_source(relative) and relative not in proof_sources:
            raise ValueError(f"Formal import has no selected proof source: {relative}")
        dependencies.append(relative)
    return sorted(set(dependencies))


def validate_proof_graph(
    graph: Mapping[str, Sequence[str]], roots: Sequence[str] | None = None
) -> None:
    """Reject a path from the selected owned proof roots to a command entry point."""
    pending = deque(
        (root, [root]) for root in sorted(graph if roots is None else roots)
    )
    visited: set[str] = set()
    while pending:
        node, path = pending.popleft()
        if is_command_source(node):
            raise ValueError(
                "Proof source imports a command module: " + " -> ".join(path)
            )
        if node in visited:
            continue
        visited.add(node)
        if node not in graph:
            raise ValueError(f"Owned formal dependency is absent: {node}")
        for dependency in graph[node]:
            pending.append((dependency, [*path, dependency]))
