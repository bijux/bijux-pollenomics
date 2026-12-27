"""Capture the actual installed numerical boundary before and after a report."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import importlib
from importlib import metadata
import os
from pathlib import Path
import platform
import stat
import sys
from types import CodeType, FunctionType, ModuleType
from typing import Any

import bijux_pollenomics_lra

ENGINE_PREFIX = "bijux_pollenomics_lra"
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_FILES = 2000
MAX_TOTAL_BYTES = 64 * 1024 * 1024


def runtime_bytes(path: Path) -> bytes:
    """Read bounded runtime bytes, allowing package-manager hardlinks only.

    Native scientific captures do not pass through this reader. No symlink or
    changing regular runtime file is accepted; linked installed files can be
    shared by the package manager without changing their consumed identity.
    """
    path = path.absolute()
    if ".." in path.parts or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("Runtime path must be literal and unaliased")
    before = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_FILE_BYTES:
        raise ValueError("Runtime member must be a bounded regular file")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        opened = os.fstat(descriptor)

        def stamp(n: os.stat_result) -> tuple[int, ...]:
            """Retain the required physical identity across runtime reads."""
            return n.st_dev, n.st_ino, n.st_size, n.st_mtime_ns, n.st_ctime_ns

        if stamp(opened) != stamp(before):
            raise ValueError("Runtime member changed before opening")
        chunks = bytearray()
        while chunk := os.read(
            descriptor, min(65536, MAX_FILE_BYTES + 1 - len(chunks))
        ):
            chunks.extend(chunk)
            if len(chunks) > MAX_FILE_BYTES:
                raise ValueError("Runtime member exceeds byte bound")
        if stamp(os.fstat(descriptor)) != stamp(opened) or stamp(
            path.stat(follow_symlinks=False)
        ) != stamp(opened):
            raise ValueError("Runtime member changed while reading")
        return bytes(chunks)
    finally:
        os.close(descriptor)


def _inventory(root: Path) -> dict[str, str]:
    """Seal the installed engine package, including its packaged resources."""
    result: dict[str, str] = {}
    total = visited = 0
    for path in root.rglob("*"):
        if "__pycache__" in path.parts:
            continue
        visited += 1
        if visited > MAX_FILES * 4:
            raise ValueError("Engine package exceeds namespace bound")
        if path.is_symlink():
            raise ValueError("Engine package cannot contain symbolic links")
        if path.is_file():
            raw = runtime_bytes(path)
            total += len(raw)
            if len(result) >= MAX_FILES or total > MAX_TOTAL_BYTES:
                raise ValueError("Engine package exceeds capture bounds")
            result[path.relative_to(root).as_posix()] = hashlib.sha256(raw).hexdigest()
    if not result:
        raise ValueError("Engine package is unavailable")
    return result


def _codes(code: CodeType) -> dict[str, CodeType]:
    """Index source-defined code bodies without executing their module."""
    result = {code.co_qualname: code}
    for value in code.co_consts:
        if isinstance(value, CodeType):
            result.update(_codes(value))
    return result


def _bindings(modules: tuple[ModuleType, ...]) -> tuple[tuple[str, str, int, int], ...]:
    """Check loaded function aliases against their defining source code.

    This is an in-process binding canary, not Python process attestation or an
    authentication of arbitrary native libraries or mutable interpreter state.
    """
    result = []
    compiled: dict[str, dict[str, CodeType]] = {}
    for module in modules:
        functions: list[tuple[str, object]] = list(vars(module).items())
        for name, candidate in tuple(functions):
            if isinstance(candidate, type) and candidate.__module__.startswith(
                (ENGINE_PREFIX, __package__, "bijux_pollenomics.core")
            ):
                for attribute, member in vars(candidate).items():
                    if hasattr(candidate, "__dataclass_fields__") and attribute in {
                        "__init__",
                        "__repr__",
                        "__eq__",
                        "__hash__",
                        "__setattr__",
                        "__delattr__",
                    }:
                        continue
                    if isinstance(member, (staticmethod, classmethod)):
                        member = member.__func__
                    functions.append((name + "." + attribute, member))
        for name, value in functions:
            if not isinstance(value, FunctionType) or not value.__module__.startswith(
                (ENGINE_PREFIX, __package__, "bijux_pollenomics.core")
            ):
                continue
            source = value.__code__.co_filename
            if source.startswith("<"):
                raise ValueError("Executed helper has no source-defined body")
            if source not in compiled:
                compiled[source] = _codes(
                    compile(
                        runtime_bytes(Path(source)),
                        source,
                        "exec",
                        dont_inherit=True,
                        optimize=sys.flags.optimize,
                    )
                )
            if compiled[source].get(value.__code__.co_qualname) != value.__code__:
                raise ValueError(
                    "Executed helper differs from its source definition: "
                    + module.__name__
                    + "."
                    + name
                )
            owner = sys.modules.get(value.__module__)
            if owner is None or value.__globals__ is not vars(owner):
                raise ValueError(
                    "Executed helper globals differ from their module: "
                    + module.__name__
                    + "."
                    + name
                )
            result.append((module.__name__, name, id(value), id(value.__code__)))
    return tuple(sorted(result))


def _required_bindings() -> None:
    """Require the direct numerical, decoding and publication aliases to be owned.

    A foreign wrapper must not disappear from the inventory merely because its
    defining module is outside the qualified Python boundary.
    """
    aliases = (
        ("computation", "LOVEr", ENGINE_PREFIX + ".reconstruction.analytical", "LOVEr"),
        ("computation", "_decode", ENGINE_PREFIX + ".resources.examples", "_decode"),
        ("computation", "runtime_bytes", __package__ + ".custody", "runtime_bytes"),
        ("publication", "read_report", __package__ + ".reading", "read_report"),
        (
            "publication",
            "publish_new_output_tree",
            "bijux_pollenomics.core.owned_tree",
            "publish_new_output_tree",
        ),
        (
            "reading",
            "read_regular_file",
            "bijux_pollenomics.core.filesystem.regular_inputs",
            "read_regular_file",
        ),
        (
            "reading",
            "validate_regular_namespace",
            "bijux_pollenomics.core.filesystem.namespaces",
            "validate_regular_namespace",
        ),
    )
    for consumer, name, owner_name, owner_attribute in aliases:
        consumer_module = importlib.import_module(__package__ + "." + consumer)
        owner = importlib.import_module(owner_name)
        value = getattr(consumer_module, name)
        if (
            value is not getattr(owner, owner_attribute)
            or not isinstance(value, FunctionType)
            or value.__module__ != owner_name
            or value.__name__ != owner_attribute
            or value.__globals__ is not vars(owner)
            or Path(value.__code__.co_filename).absolute()
            != Path(str(owner.__file__)).absolute()
        ):
            raise ValueError(
                "Required direct callable has a foreign binding: "
                + consumer
                + "."
                + name
            )

    classes = (
        ("publication", "DirectoryAnchor", "bijux_pollenomics.core.filesystem.anchors"),
        (
            "publication",
            "OwnedTreeWriter",
            "bijux_pollenomics.core.filesystem.owned_writes",
        ),
        ("publication", "ExecutionCapture", __package__ + ".custody"),
    )
    for consumer, name, owner_name in classes:
        consumer_module = importlib.import_module(__package__ + "." + consumer)
        owner = importlib.import_module(owner_name)
        value = getattr(consumer_module, name)
        if (
            value is not getattr(owner, name)
            or not isinstance(value, type)
            or value.__module__ != owner_name
        ):
            raise ValueError(
                "Required direct class has a foreign binding: " + consumer + "." + name
            )


def _modules() -> tuple[ModuleType, ...]:
    """Select the qualified engine, report and publication Python boundary."""
    names = [
        name
        for name in sys.modules
        if name
        in (
            ENGINE_PREFIX,
            __package__,
            "bijux_pollenomics.core.owned_tree",
            "bijux_pollenomics.core.filesystem",
        )
        or name.startswith(
            (
                ENGINE_PREFIX + ".",
                __package__ + ".",
                "bijux_pollenomics.core.filesystem.",
            )
        )
    ]
    return tuple(
        sys.modules[name]
        for name in sorted(names)
        if isinstance(sys.modules[name], ModuleType)
    )


@dataclass(frozen=True)
class ExecutionCapture:
    """An actual engine root and immutable source-byte/binding snapshot."""

    engine_root: Path
    repository: Path | None
    files: tuple[tuple[str, str], ...]
    runtime: tuple[tuple[str, str], ...]
    bindings: tuple[tuple[str, str, int, int], ...]

    @classmethod
    def capture(cls, repository: Path | None) -> ExecutionCapture:
        """Refuse a declared checkout that is not the executed engine origin."""
        # Import all direct producer/reader helpers before sealing the boundary.
        for suffix in ("computation", "publication", "reading"):
            importlib.import_module(__package__ + "." + suffix)
        _required_bindings()
        filename = bijux_pollenomics_lra.__file__
        if filename is None:
            raise ValueError("Installed LRA package origin is unavailable")
        root = Path(filename).absolute().parent
        if repository is not None:
            repository = repository.absolute()
            declared = (
                repository / "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra"
            )
            if declared != root:
                raise ValueError("Declared repository differs from executed LRA origin")
        files = _inventory(root)
        producer = Path(__file__).absolute().parent
        files.update(
            {
                "producer/" + name: digest
                for name, digest in _inventory(producer).items()
            }
        )
        for module in _modules():
            module_filename = getattr(module, "__file__", None)
            if module_filename is None:
                raise ValueError("Executed module origin is unavailable")
            path = Path(module_filename).absolute()
            if module.__name__.startswith(ENGINE_PREFIX):
                if not path.is_relative_to(root):
                    raise ValueError("Executed engine helper has a foreign origin")
            else:
                files["producer/" + module.__name__] = hashlib.sha256(
                    runtime_bytes(path)
                ).hexdigest()
        runtime = {
            "python": platform.python_version(),
            **{
                name: metadata.version(name)
                for name in (
                    "bijux-pollenomics",
                    "bijux-pollenomics-dev",
                    "bijux-pollenomics-lra",
                    "numpy",
                    "scipy",
                    "pandas",
                )
            },
        }
        return cls(
            root,
            repository,
            tuple(sorted(files.items())),
            tuple(sorted(runtime.items())),
            _bindings(_modules()),
        )

    def check(self) -> None:
        """Require fresh byte and loaded-helper equality before publication."""
        if type(self).capture(self.repository) != self:
            raise ValueError(
                "Executed source or runtime bindings changed during report"
            )

    def provenance(self) -> dict[str, Any]:
        """Export portable logical pins without machine-local absolute paths."""
        return {
            "mode": "repository" if self.repository is not None else "installed",
            "engine_files": {
                name: pin
                for name, pin in self.files
                if not name.startswith("producer/")
            },
            "producer_files": {
                name.removeprefix("producer/"): pin
                for name, pin in self.files
                if name.startswith("producer/")
            },
            "runtime_versions": dict(self.runtime),
            "binding_scope": "required direct aliases and source-defined owned function canaries; not whole-process attestation",
        }
