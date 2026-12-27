"""Cooperative, persistent reservations for a local LRA cache."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
import errno
import os
import secrets
import stat

try:
    import fcntl
except ImportError:  # pragma: no cover - unsupported platforms refuse below
    fcntl = None  # type: ignore[assignment]

from ....core.filesystem import DirectoryAnchor
from ....core.filesystem.owned_writes import _rename_noreplace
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


def _lock(descriptor: int, key: str) -> None:
    if fcntl is None:
        raise LRARefusal("lra_cache_lock_unsupported", key)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        raise LRARefusal("lra_cache_busy", key) from exc
    except OSError as exc:
        raise LRARefusal("lra_cache_lock_unsupported", key) from exc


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
    try:
        descriptor = os.open(name, flags, dir_fd=anchor.fd)
    except FileNotFoundError:
        descriptor = None
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.EACCES, errno.ENXIO, errno.EISDIR):
            raise LRARefusal("lra_cache_busy", key) from exc
        raise
    if descriptor is None and not create:
        yield None
        return
    if descriptor is None:
        private_name = f".{key}.cache.pending-{secrets.token_hex(16)}"
        descriptor = os.open(
            private_name, flags | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=anchor.fd
        )
        try:
            _lock(descriptor, key)
            if os.write(descriptor, _MARKER) != len(_MARKER):
                raise LRARefusal("lra_cache_lock_unsupported", key)
            os.fsync(descriptor)
            anchor.check()
            check_reservation(anchor, private_name, descriptor, key)
            try:
                _rename_noreplace(anchor.fd, private_name, name)
            except FileExistsError:
                # The losing private inode is retained; the winner's name is
                # never replaced or removed. Reopen it under the same protocol.
                try:
                    winner = os.open(name, flags, dir_fd=anchor.fd)
                except OSError as exc:
                    raise LRARefusal("lra_cache_busy", key) from exc
                os.close(descriptor)
                descriptor = winner
                _lock(descriptor, key)
            except OSError as exc:
                if exc.errno == errno.ENOTSUP:
                    raise LRARefusal("lra_cache_lock_unsupported", key) from exc
                raise
        except BaseException:
            os.close(descriptor)
            raise
    else:
        try:
            _lock(descriptor, key)
        except BaseException:
            os.close(descriptor)
            raise
    try:
        node = os.fstat(descriptor)
        if not stat.S_ISREG(node.st_mode) or node.st_nlink != 1:
            raise LRARefusal("lra_cache_busy", key)
        if os.pread(descriptor, len(_MARKER) + 1, 0) != _MARKER:
            raise LRARefusal("lra_cache_busy", key)
        anchor.check()
        check_reservation(anchor, name, descriptor, key)
        yield descriptor
    finally:
        # Closing releases the advisory lock; the shared name is never unlinked.
        os.close(descriptor)
