"""Capture the actual installed numerical boundary before and after a report."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from importlib import metadata
import os
from pathlib import Path
import platform
import stat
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
        from .bindings import capture_bindings, source_modules

        modules = source_modules()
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
        for module in modules:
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
            capture_bindings(modules),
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
            "binding_scope": "source-declared owned helper closure and canonical import aliases; not whole-process attestation",
        }
