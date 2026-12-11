"""Publish a completed numerical bundle without replacing another path."""

from __future__ import annotations

from collections.abc import Callable
import ctypes
import errno
import os
from pathlib import Path
import sys
import tempfile


def _platform() -> str:
    return sys.platform


def _rename_no_replace(source: Path, destination: Path) -> None:
    """Use an OS no-replace operation; never fall back to check-then-rename."""
    if _platform() == "win32":
        try:
            os.rename(source, destination)
        except FileExistsError as exc:
            raise FileExistsError(
                errno.EEXIST, "Refusing to replace an existing bundle", str(destination)
            ) from exc
        return
    library = ctypes.CDLL(None, use_errno=True)
    if _platform() == "darwin" and hasattr(library, "renamex_np"):
        rename = library.renamex_np
        rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        rename.restype = ctypes.c_int
        result = rename(os.fsencode(source), os.fsencode(destination), 4)
    elif _platform().startswith("linux") and hasattr(library, "renameat2"):
        rename = library.renameat2
        rename.argtypes = [
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_uint,
        ]
        rename.restype = ctypes.c_int
        result = rename(-100, os.fsencode(source), -100, os.fsencode(destination), 1)
    else:
        raise OSError(
            errno.ENOTSUP, "Atomic no-replace publication unavailable", str(destination)
        )
    if result:
        error = ctypes.get_errno()
        if error in (errno.EEXIST, errno.ENOTEMPTY):
            raise FileExistsError(
                error, "Refusing to replace an existing bundle", str(destination)
            )
        if error in (errno.ENOSYS, errno.EINVAL, errno.ENOTSUP):
            raise OSError(errno.ENOTSUP, os.strerror(error), str(destination))
        raise OSError(error, os.strerror(error), str(destination))


def publish_bundle(
    directory: str | Path,
    build: Callable[[Path], None],
    validate: Callable[[Path], None],
) -> Path:
    """Stage privately, verify, and publish an absent sibling without replacement.

    The owned staging directory becomes the destination on success. On failure
    it is preserved because its descendants cannot be assumed to be writer-owned.
    """
    requested = Path(directory)
    if (
        requested.name in ("", ".", "..")
        or requested.is_symlink()
        or requested.exists()
    ):
        raise FileExistsError(f"Refusing to replace an existing bundle: {requested}")
    requested.parent.mkdir(parents=True, exist_ok=True)
    parent = requested.parent.resolve(strict=True)
    destination = parent / requested.name
    if os.path.lexists(destination):
        raise FileExistsError(f"Refusing to replace an existing bundle: {requested}")
    stage = Path(tempfile.mkdtemp(prefix=f".{requested.name}.staging-", dir=parent))
    identity = stage.stat(follow_symlinks=False)

    def require_owned_stage() -> None:
        current = stage.stat(follow_symlinks=False)
        if stage.is_symlink() or (current.st_dev, current.st_ino) != (
            identity.st_dev,
            identity.st_ino,
        ):
            raise RuntimeError("Staging directory ownership changed")

    build(stage)
    require_owned_stage()
    validate(stage)
    require_owned_stage()
    _rename_no_replace(stage, destination)
    return destination
