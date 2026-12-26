"""Confined, non-overwriting artifact publication for Swedish source registers."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
import os
from pathlib import Path
import tempfile
from typing import IO


@contextmanager
def new_artifact(repository: Path, output: Path, suffix: str) -> Iterator[IO[bytes]]:
    """Write under repository artifacts and publish only after a successful write."""
    root = repository.resolve(strict=True)
    artifacts = root / "artifacts"
    if artifacts.is_symlink() or not artifacts.is_dir():
        raise ValueError("Repository artifacts must be an ordinary directory")
    artifacts = artifacts.resolve(strict=True)
    destination = output if output.is_absolute() else root / output
    parent = destination.parent.resolve(strict=True)
    if not parent.is_relative_to(artifacts):
        raise ValueError("Output must remain inside repository artifacts")
    if destination.suffix != suffix:
        raise ValueError(f"Output must have a {suffix} suffix")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=parent, suffix=suffix, delete=False
        ) as handle:
            temporary = Path(handle.name)
            yield handle.file
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, parent / destination.name)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
