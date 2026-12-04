"""Resolve workspace ownership from source or packaged build metadata."""

from __future__ import annotations

from collections.abc import Callable
from importlib import metadata
from pathlib import Path
import re
import tomllib
from typing import Any


def project_members(raw: bytes) -> tuple[str, ...]:
    """Read the only manually maintained workspace membership list."""
    data = tomllib.loads(raw.decode("utf-8"))
    members = data["tool"]["bijux_pollenomics"]["packages"]
    if not isinstance(members, list) or not members:
        raise ValueError("workspace packages must be a nonempty list")
    if any(
        not isinstance(name, str)
        or re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) is None
        for name in members
    ):
        raise ValueError("invalid workspace distribution name")
    if len(set(members)) != len(members):
        raise ValueError("duplicate workspace distribution")
    return tuple(members)


def ownerships(
    root: bytes, read_project: Callable[[str], bytes]
) -> tuple[dict[str, Any], ...]:
    """Validate member identities and package-owned architecture roles."""
    members = project_members(root)
    if len(members) != 4:
        raise ValueError("exactly four workspace distributions required")
    host_name = "bijux-pollenomics"
    result: list[dict[str, Any]] = []
    roles: set[str] = set()
    modules: set[str] = set()
    dependency_sets: dict[str, set[str]] = {}
    for name in members:
        data = tomllib.loads(read_project(name).decode("utf-8"))
        project = data["project"]
        if project["name"] != name:
            raise ValueError(f"workspace project identity differs: {name}")
        module = name.replace("-", "_")
        if module in modules:
            raise ValueError(f"duplicate workspace import root: {name}")
        dependencies = project.get("dependencies", [])
        if not isinstance(dependencies, list) or any(
            not isinstance(d, str) for d in dependencies
        ):
            raise ValueError(f"invalid workspace dependencies: {name}")
        dependency_names: set[str] = set()
        for dependency in dependencies:
            match = re.match(r"[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*", dependency)
            if match is None:
                raise ValueError(f"invalid workspace dependency: {name}")
            dependency_names.add(re.sub(r"[-_.]+", "-", match.group().lower()))
        dependency_sets[name] = dependency_names
        scripts = project.get("scripts", {})
        extensions = project.get("entry-points", {}).get(
            "bijux_pollenomics.extensions", {}
        )
        if not isinstance(scripts, dict) or not isinstance(extensions, dict):
            raise ValueError(f"invalid workspace entry points: {name}")
        alias_marker = (
            name in scripts
            and isinstance(scripts[name], str)
            and scripts[name].startswith(module + ".")
        )
        if extensions and (
            len(extensions) != 1
            or any(
                not isinstance(entry, str) or not entry.startswith(module + ".")
                for entry in extensions.values()
            )
        ):
            raise ValueError(f"invalid workspace extension: {name}")
        if name == host_name:
            if extensions or not alias_marker:
                raise ValueError(f"invalid host entry points: {name}")
            role = "host"
        elif extensions:
            if alias_marker:
                raise ValueError(f"ambiguous workspace role: {name}")
            role = "engine"
        elif alias_marker:
            if dependency_names != {host_name}:
                raise ValueError(f"invalid alias dependencies: {name}")
            role = "alias"
        else:
            role = "developer"
        info = data.get("tool", {}).get("bijux_pollenomics", {}).get("architecture")
        if role == "engine":
            if info is not None:
                raise ValueError(f"unexpected workspace ownership metadata: {name}")
            responsibility = project.get("description")
            forbidden = ["canonical host runtime", "compatibility alias"]
        else:
            if not isinstance(info, dict) or set(info) != {
                "responsibility",
                "forbidden_ownership",
            }:
                raise ValueError(f"unexpected workspace ownership metadata: {name}")
            responsibility, forbidden = (
                info["responsibility"],
                info["forbidden_ownership"],
            )
        if (
            not isinstance(responsibility, str)
            or not responsibility
            or not isinstance(forbidden, list)
            or any(not isinstance(x, str) or not x for x in forbidden)
        ):
            raise ValueError(f"invalid workspace ownership: {name}")
        if role in roles:
            raise ValueError(f"duplicate workspace role: {name}")
        roles.add(role)
        modules.add(module)
        result.append(
            {
                "role": role,
                "distribution_name": name,
                "owner_package": module,
                "responsibility": responsibility,
                "forbidden_ownership": tuple(forbidden),
            }
        )
    if roles != {"host", "developer", "engine", "alias"}:
        raise ValueError("workspace roles incomplete")
    developer = next(item for item in result if item["role"] == "developer")
    engine = next(item for item in result if item["role"] == "engine")
    if (
        not {host_name, engine["distribution_name"]}
        <= dependency_sets[developer["distribution_name"]]
    ):
        raise ValueError("developer dependencies omit host or engine")
    return tuple(
        sorted(
            result,
            key=lambda item: {"host": 0, "developer": 1, "alias": 2, "engine": 3}[
                item["role"]
            ],
        )
    )


def _physical(path: Path) -> bytes:
    if any(item.is_symlink() for item in (path, *path.parents)) or not path.is_file():
        raise ValueError(f"workspace metadata is missing or symbolic: {path}")
    return path.read_bytes()


def validate_source_members(root: Path, members: tuple[str, ...]) -> None:
    """Refuse undeclared and symbolic package owners in a source checkout."""
    actual = set()
    for candidate in (root / "packages").iterdir():
        if candidate.is_symlink():
            raise ValueError(f"symbolic workspace package: {candidate}")
        if candidate.is_dir() and (candidate / "pyproject.toml").exists():
            actual.add(candidate.name)
    if actual != set(members):
        raise ValueError(f"workspace members differ: {sorted(actual ^ set(members))}")


def source_workspace(package: Path) -> tuple[Path, bool]:
    """Resolve a checkout or self-contained source archive without guessing."""
    snapshot = package / "_workspace"
    checkout = package.parent.parent
    if snapshot.is_symlink():
        raise ValueError(f"symbolic workspace snapshot: {snapshot}")
    if snapshot.exists():
        if not snapshot.is_dir():
            raise ValueError(f"workspace snapshot must be a directory: {snapshot}")
        _physical(snapshot / "pyproject.toml")
        competing = checkout / "pyproject.toml"
        if (
            competing.exists() or competing.is_symlink()
        ) and package.parent.name == "packages":
            candidate = _physical(competing)
            try:
                is_checkout = "bijux-pollenomics" in project_members(candidate)
            except KeyError:
                is_checkout = False
            if is_checkout:
                raise ValueError(
                    "ambiguous source checkout and packaged workspace snapshot"
                )
        return snapshot, False
    if package.parent.name != "packages" or package.name != "bijux-pollenomics":
        raise ValueError("workspace source or packaged snapshot required")
    return checkout, True


def workspace_ownerships() -> tuple[dict[str, Any], ...]:
    """Read from the exact source layout or this installed distribution's snapshot."""
    path = Path(__file__).absolute()
    checkout_layout = path.parts[-6:-1] == (
        "packages",
        "bijux-pollenomics",
        "src",
        "bijux_pollenomics",
        "architecture",
    )
    archive_layout = path.parts[-4:-1] == (
        "src",
        "bijux_pollenomics",
        "architecture",
    ) and (
        (path.parents[3] / "_workspace").exists()
        or (path.parents[3] / "_workspace").is_symlink()
    )
    if checkout_layout or archive_layout:
        package = path.parents[3]
        root, checkout = source_workspace(package)
        raw = _physical(root / "pyproject.toml")
        if checkout:
            validate_source_members(root, project_members(raw))

        def read_source(name: str) -> bytes:
            project = (
                package / "pyproject.toml"
                if not checkout and name == "bijux-pollenomics"
                else root / "packages" / name / "pyproject.toml"
            )
            return _physical(project)

        return ownerships(raw, read_source)
    distribution = metadata.distribution("bijux-pollenomics")
    origin = distribution.locate_file(
        "bijux_pollenomics/architecture/workspace_metadata.py"
    )
    if Path(str(origin)).absolute() != path:
        raise ValueError(
            "installed workspace metadata belongs to another host distribution"
        )

    def read(name: str) -> bytes:
        value = distribution.read_text(name)
        if value is None:
            raise ValueError(f"missing packaged workspace metadata: {name}")
        return value.encode("utf-8")

    return ownerships(
        read("extra_metadata/workspace/pyproject.toml"),
        lambda name: read(f"extra_metadata/workspace/packages/{name}/pyproject.toml"),
    )
