"""Check canonical module identity in a fresh interpreter."""

from __future__ import annotations

import importlib
import importlib.resources
import importlib.util
from pathlib import Path
import sys


def main() -> None:
    """Check shared import identity and canonical metadata in one interpreter."""
    order = sys.argv[1]
    suffixes: tuple[str, ...] = (
        "config",
        "architecture",
        "architecture.workspace_metadata",
        "reporting.api",
        "reporting.service",
        "command_line.parsing",
    )
    if sys.argv[2] == "reverse":
        suffixes = tuple(reversed(suffixes))
    for suffix in suffixes:
        canonical_name = f"bijux_pollenomics.{suffix}"
        alias_name = f"pollenomics.{suffix}"
        names = (
            (canonical_name, alias_name)
            if order == "canonical"
            else (alias_name, canonical_name)
        )
        first = importlib.import_module(names[0])
        original_spec = first.__spec__
        original_loader = first.__loader__
        original_package = first.__package__
        second = importlib.import_module(names[1])
        assert first is second
        canonical = sys.modules[canonical_name]
        assert sys.modules[alias_name] is canonical
        assert canonical.__name__ == canonical_name
        assert canonical.__spec__ is not None
        assert canonical.__spec__.name == canonical_name
        assert canonical.__spec__.origin == canonical.__file__
        assert canonical.__loader__ is canonical.__spec__.loader
        if order == "canonical":
            assert canonical.__spec__ is original_spec
            assert canonical.__loader__ is original_loader
            assert canonical.__package__ == original_package
        expected_package = (
            canonical_name
            if hasattr(canonical, "__path__")
            else canonical_name.rpartition(".")[0]
        )
        assert canonical.__package__ == expected_package
        assert importlib.util.find_spec(canonical_name) is canonical.__spec__
        assert importlib.util.find_spec(alias_name) is canonical.__spec__
        assert importlib.reload(canonical) is canonical
        assert importlib.reload(sys.modules[alias_name]) is canonical
        assert (
            canonical.__spec__ is not None and canonical.__spec__.name == canonical_name
        )
        assert sys.modules[alias_name] is canonical
    canonical_public = importlib.import_module(
        "bijux_pollenomics.architecture.workspace_metadata"
    )
    alias_public = importlib.import_module(
        "pollenomics.architecture.workspace_metadata"
    )
    assert canonical_public.workspace_ownerships is alias_public.workspace_ownerships
    native = importlib.resources.files("bijux_pollenomics.architecture")
    alias = importlib.resources.files("pollenomics.architecture")
    assert (native / "__init__.py").read_bytes() == (alias / "__init__.py").read_bytes()
    if len(sys.argv) > 3:
        origin_file = importlib.import_module("pollenomics").__file__
        runtime_file = importlib.import_module("bijux_pollenomics").__file__
        assert origin_file is not None and runtime_file is not None
        origin = Path(origin_file).resolve()
        runtime = Path(runtime_file).resolve()
        assert "site-packages" in origin.parts and "site-packages" in runtime.parts
        print("installed origin confirmed")


if __name__ == "__main__":
    main()
