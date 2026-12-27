"""Cooperative, persistent reservations for a local LRA cache."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
import errno
import os
import stat

try:
    import fcntl
except ImportError:  # pragma: no cover - unsupported platforms refuse below
    fcntl = None  # type: ignore[assignment]

from ....core.filesystem import DirectoryAnchor
from ..engine.errors import LRARefusal

_MARKER = b"bijux-lra-cache-advisory-lock.v1\n"


def check_reservation(
    anchor: DirectoryAnchor, name: str, descriptor: int, key: str
) -> None:
    """Require the locked file and marker to remain attached to the cache."""
    try:
        attached = os.stat(name, dir_fd=anchor.fd, follow_symlinks=False)
        opened = os.fstat(descriptor)
        content = os.pread(descriptor, len(_MARKER) + 1, 0)
    except OSError as exc:
        raise LRARefusal("lra_cache_lock_changed", key) from exc
    if (
        not stat.S_ISREG(attached.st_mode)
        or attached.st_nlink != 1
        or (attached.st_dev, attached.st_ino) != (opened.st_dev, opened.st_ino)
        or content != _MARKER
    ):
        raise LRARefusal("lra_cache_lock_changed", key)


@contextmanager
def cache_reservation(
    anchor: DirectoryAnchor, name: str, key: str, *, create: bool
) -> Iterator[int | None]:
    """Hold a local advisory reservation without unlinking its shared name.

    Unknown existing files are legacy or foreign evidence and are never changed.
    The persistent marker requires cooperating clients and reliable local flock;
    older cache clients conservatively see it as busy, even while unlocked.
    """
    if fcntl is None or not hasattr(os, "O_NOFOLLOW"):
        raise LRARefusal("lra_cache_lock_unsupported", key)
    anchor.check()
    flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
    created = False
    try:
        if create:
            try:
                descriptor = os.open(
                    name, flags | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=anchor.fd
                )
                created = True
            except FileExistsError:
                descriptor = os.open(name, flags, dir_fd=anchor.fd)
        else:
            try:
                descriptor = os.open(name, flags, dir_fd=anchor.fd)
            except FileNotFoundError:
                descriptor = None
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOENT, errno.EACCES, errno.ENXIO):
            raise LRARefusal("lra_cache_busy", key) from exc
        raise
    if descriptor is None:
        yield None
        return
    try:
        node = os.fstat(descriptor)
        if not stat.S_ISREG(node.st_mode) or node.st_nlink != 1:
            raise LRARefusal("lra_cache_busy", key)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise LRARefusal("lra_cache_busy", key) from exc
        except OSError as exc:
            raise LRARefusal("lra_cache_lock_unsupported", key) from exc
        if created:
            if os.write(descriptor, _MARKER) != len(_MARKER):
                raise LRARefusal("lra_cache_lock_unsupported", key)
            os.fsync(descriptor)
        elif os.pread(descriptor, len(_MARKER) + 1, 0) != _MARKER:
            raise LRARefusal("lra_cache_busy", key)
        anchor.check()
        check_reservation(anchor, name, descriptor, key)
        yield descriptor
    finally:
        # Closing releases the advisory lock; the shared name is never unlinked.
        os.close(descriptor)
