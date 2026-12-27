"""Bind executing presentation helpers and runtime resources to fixed owners."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from hashlib import sha256
from importlib import import_module, metadata
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

from ...swedish_source_use import neotoma_json
from ..observed_profiles import render as observed_render
from . import accessibility, layout, records, runtime_files, svg
from .runtime_files import read_runtime_file

_BASE = "bijux_pollenomics_dev.source_completion.pollen_reconstruction."
_OWNERS = {
    **{
        _BASE + "site_plates." + name: "site_plates/" + name + ".py"
        for name in (
            "products",
            "custody",
            "runtime_files",
            "records",
            "layout",
            "accessibility",
            "svg",
            "printing",
            "font",
        )
    },
    _BASE + "observed_profiles.render": "observed_profiles/render.py",
    _BASE + "observed_profiles.publication": "observed_profiles/publication.py",
}


def _contract() -> str:
    return neotoma_json.native_json_text(
        {
            "row_fields": records.FIELDS,
            "owner_fields": records.OWNERS,
            "drawing_fields": layout.DRAW_FIELDS,
            "page": [svg.WIDTH, svg.HEIGHT],
            "table_style": accessibility.STYLE,
            "svg_namespace": svg.NS,
        }
    )


def _aliases() -> None:
    aliases: tuple[tuple[Any, str, Any], ...] = (
        (layout, "depth_axis", observed_render.depth_axis),
        (layout, "native_json_text", neotoma_json.native_json_text),
        (svg, "native_json_text", neotoma_json.native_json_text),
        (accessibility, "native_json_text", neotoma_json.native_json_text),
        (svg, "description", accessibility.description),
        (svg, "text", accessibility.text),
        (layout, "PlateRecords", records.PlateRecords),
        (svg, "PlateRecords", records.PlateRecords),
        (accessibility, "PlateRecords", records.PlateRecords),
    )
    if read_runtime_file is not runtime_files.read_runtime_file or any(
        getattr(module, name) is not owner for module, name, owner in aliases
    ):
        raise ValueError("Plate helper callable differs from its declared owner")


@dataclass(frozen=True)
class PlateOwners:
    """Captured executing presentation sources and selected PDF runtime bytes."""

    snapshots: tuple[tuple[Path, bytes], ...]
    runtime_snapshots: tuple[tuple[Path, bytes], ...]
    bindings: tuple[tuple[Any, str, Any, Any], ...]
    runtime_contract: str
    versions: dict[str, str]

    def assert_unchanged(self) -> None:
        """Recheck captured helpers, contracts and source/resource bytes."""
        _aliases()
        if any(
            _binding_value(module, name) is not value
            or getattr(value, "__code__", None) is not code
            for module, name, value, code in self.bindings
        ):
            raise ValueError("Plate executing owner callable changed")
        if (
            _contract() != self.runtime_contract
            or any(
                read_regular_file(path, max_bytes=8 * 1024 * 1024) != captured
                for path, captured in self.snapshots
            )
            or any(
                read_runtime_file(path, max_bytes=8 * 1024 * 1024) != captured
                for path, captured in self.runtime_snapshots
            )
        ):
            raise ValueError("Plate producer or runtime contract changed")

    def receipt(self, repository: Path) -> dict[str, Any]:
        """Record observed owner hashes and the bounded PDF runtime scope."""
        return {
            "source_sha256": {
                str(path.relative_to(repository))
                if path.is_relative_to(repository)
                else "pdf-runtime/" + str(path).split("/pypdf/", 1)[-1]: sha256(
                    data
                ).hexdigest()
                for path, data in (*self.snapshots, *self.runtime_snapshots)
            },
            "runtime": self.versions,
            "contract_sha256": sha256(self.runtime_contract.encode()).hexdigest(),
            "scope": "captured_executing_presentation_owners_not_source_authorization_or_whole_runtime_attestation",
        }


def _binding_value(container: Any, name: str) -> Any:
    value = getattr(container, name)
    return getattr(value, "__func__", value)


def _declared_bindings(
    module: Any, expected: Path, captured: bytes
) -> list[tuple[Any, str, Any, Any]]:
    """Derive helper names from captured source, including private class methods."""
    tree = ast.parse(captured)
    bindings: list[tuple[Any, str, Any, Any]] = []

    def bind(container: Any, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        value = _binding_value(container, node.name)
        code = getattr(value, "__code__", None)
        if (
            code is None
            or Path(code.co_filename).resolve() != expected
            or value.__name__ != node.name
        ):
            raise ValueError("Plate callable does not execute its selected owner")
        bindings.append((container, node.name, value, code))

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            bind(module, node)
        elif isinstance(node, ast.ClassDef):
            owner = getattr(module, node.name)
            bindings.append((module, node.name, owner, None))
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    bind(owner, child)
    return bindings


def capture_owners(repository: Path) -> PlateOwners:
    """Bind explicit candidate filenames before generating any private peer."""
    root = repository.resolve(strict=True)
    source = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction"
    )
    paths = []
    snapshots = {}
    bindings = []
    for name, filename in _OWNERS.items():
        module = import_module(name)
        expected = source / filename
        if module.__file__ is None or Path(module.__file__).resolve() != expected:
            raise ValueError("Plate producer is not the selected checkout owner")
        paths.append(expected)
        snapshots[expected] = read_regular_file(expected, max_bytes=8 * 1024 * 1024)
        bindings.extend(_declared_bindings(module, expected, snapshots[expected]))
    expected_json = source.parent / "swedish_source_use/neotoma_json.py"
    if Path(str(neotoma_json.__file__)).resolve() != expected_json:
        raise ValueError("Plate exact JSON owner is foreign")
    paths.append(expected_json)
    snapshots[expected_json] = read_regular_file(
        expected_json, max_bytes=8 * 1024 * 1024
    )
    bindings.extend(
        _declared_bindings(neotoma_json, expected_json, snapshots[expected_json])
    )
    font_root = source / "site_plates/fonts"
    paths.extend(
        font_root / name for name in ("DejaVuSans.ttf", "LICENSE_DEJAVU", "source.json")
    )
    import pypdf  # type: ignore[import-not-found,unused-ignore]

    pdf_root = Path(pypdf.__file__).resolve().parent
    runtime_snapshots = tuple(
        (path, read_runtime_file(path, max_bytes=8 * 1024 * 1024))
        for path in sorted(pdf_root.rglob("*.py"))
    )
    _aliases()
    for path in paths:
        if path not in snapshots:
            snapshots[path] = read_regular_file(path, max_bytes=8 * 1024 * 1024)
    captured = PlateOwners(
        tuple(snapshots.items()),
        runtime_snapshots,
        tuple(bindings),
        _contract(),
        {"pypdf": metadata.version("pypdf")},
    )
    captured.assert_unchanged()
    return captured
