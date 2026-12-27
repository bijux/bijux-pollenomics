"""Capture bounded installed PDF runtime bytes without native-source admission."""

from __future__ import annotations

import os
from pathlib import Path
import stat


def _identity(value: os.stat_result) -> tuple[int, ...]:
    return (
        value.st_dev,
        value.st_ino,
        value.st_mode,
        value.st_size,
        value.st_mtime_ns,
        value.st_ctime_ns,
    )


def read_runtime_file(path: Path, *, max_bytes: int) -> bytes:
    """Read a stable regular runtime file, allowing installer-owned hardlinks.

    Scientific sources and bundled fonts retain their separate unaliased reader.
    This helper admits no source-use permission and never follows a leaf symlink.
    """
    if type(max_bytes) is not int or max_bytes < 1:
        raise ValueError("A positive PDF runtime byte limit is required")
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as error:
        raise ValueError("PDF runtime file is unavailable or redirected") from error
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_size > max_bytes:
            raise ValueError("PDF runtime file must be bounded and regular")
        chunks = []
        total = 0
        while block := os.read(descriptor, min(1024 * 1024, max_bytes + 1)):
            total += len(block)
            if total > max_bytes:
                raise ValueError("PDF runtime file exceeds its byte limit")
            chunks.append(block)
        after = os.fstat(descriptor)
        current = path.stat(follow_symlinks=False)
        if (
            _identity(before) != _identity(after)
            or _identity(before) != _identity(current)
            or total != before.st_size
        ):
            raise ValueError("PDF runtime file changed during capture")
        return b"".join(chunks)
    except OSError as error:
        raise ValueError("PDF runtime file changed or became unavailable") from error
    finally:
        os.close(descriptor)
