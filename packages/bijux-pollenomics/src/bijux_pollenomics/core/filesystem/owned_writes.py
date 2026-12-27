"""Exclusive bounded writes anchored to one owned ordinary directory inode."""

from __future__ import annotations

from collections.abc import Iterable
import ctypes
import errno
import hashlib
import os
from pathlib import Path, PurePosixPath
import secrets
import stat
import sys
from threading import RLock
from types import TracebackType

from .namespaces import validate_regular_namespace


def _rename_noreplace(
    descriptor: int,
    source: str,
    target: str,
    *,
    destination_descriptor: int | None = None,
) -> None:
    """Attach one private entry without replacing a competing entry."""
    if any(len(OwnedTreeWriter._parts(name)) != 1 for name in (source, target)):
        raise ValueError("Exclusive attachment requires literal child components")
    destination = (
        descriptor if destination_descriptor is None else destination_descriptor
    )
    if any(not stat.S_ISDIR(os.fstat(fd).st_mode) for fd in (descriptor, destination)):
        raise ValueError("Exclusive attachment requires an open parent directory")
    library = ctypes.CDLL(None, use_errno=True)
    if sys.platform == "darwin" and hasattr(library, "renameatx_np"):
        rename, flags = library.renameatx_np, 4
    elif sys.platform == "linux" and hasattr(library, "renameat2"):
        rename, flags = library.renameat2, 1
    else:
        raise OSError(errno.ENOTSUP, "Exclusive descriptor-relative rename unsupported")
    rename.argtypes = [
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    ]
    rename.restype = ctypes.c_int
    if rename(descriptor, os.fsencode(source), destination, os.fsencode(target), flags):
        error = ctypes.get_errno()
        if error in {errno.EEXIST, errno.ENOTEMPTY}:
            raise FileExistsError(error, os.strerror(error), target)
        if error in {errno.ENOSYS, errno.EINVAL, errno.ENOTSUP}:
            error = errno.ENOTSUP
        raise OSError(error, os.strerror(error), target)


def _rename_directory(
    descriptor: int,
    source: str,
    target: str,
    *,
    destination_descriptor: int | None = None,
) -> None:
    """Attach an owned private directory through the shared rename primitive."""
    _rename_noreplace(
        descriptor, source, target, destination_descriptor=destination_descriptor
    )


class OwnedTreeWriter:
    """Write new files without following replaced roots or child directories.

    The constructor creates an absent root through exclusive atomic attachment.
    This writer exclusively owns its unpredictable private creation
    names; other writers may compete for canonical names. Open directory
    descriptors, exact inode checks and exclusive attachment preserve those
    competing entries. Failures retain all private owned evidence. Concurrent
    writes through this instance share its byte and file limits; callers must
    coordinate closing, publication and any subclass-owned state separately.
    """

    def __init__(
        self,
        root: Path,
        *,
        max_bytes: int,
        max_files: int,
        private: bool = False,
        expected_parent: tuple[int, int] | None = None,
    ) -> None:
        """Create an absent root for explicitly bounded exclusive writes."""
        if any(
            type(value) is not int or value <= 0 for value in (max_bytes, max_files)
        ):
            raise ValueError("Owned writes require positive native finite budgets")
        if (
            sys.platform not in {"darwin", "linux"}
            or not hasattr(os, "O_NOFOLLOW")
            or not hasattr(os, "O_DIRECTORY")
            or not {os.open, os.mkdir, os.stat} <= os.supports_dir_fd
        ):
            raise OSError(
                errno.ENOTSUP, "Descriptor-bound owned writes are unsupported"
            )
        if type(private) is not bool:
            raise ValueError("Owned write privacy must be explicit")
        if expected_parent is not None and (
            not isinstance(expected_parent, tuple)
            or len(expected_parent) != 2
            or any(type(value) is not int or value < 0 for value in expected_parent)
        ):
            raise ValueError(
                "Expected parent identity must contain native device and inode"
            )
        self._directory_mode = 0o700 if private else 0o777
        self._file_mode = 0o600 if private else 0o666
        self.root = Path(root)
        self._max_bytes, self._max_files = max_bytes, max_files
        self._bytes = 0
        self._write_lock = RLock()
        self._writing = False
        self._directory_creations = 0
        self._files: set[str] = set()
        self._file_identities: dict[str, tuple[int, int, int, int, int]] = {}
        self._root_fd = -1
        self._flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        if not self.root.is_absolute():
            raise ValueError("Owned staging root must be an absolute canonical path")
        parent = self.root.parent
        self._physical_directory(parent)
        initial = parent.stat(follow_symlinks=False)
        if (
            expected_parent is not None
            and (initial.st_dev, initial.st_ino) != expected_parent
        ):
            raise ValueError("Owned staging parent changed since validation")
        descriptor = os.open(parent, self._flags)
        try:
            opened = os.fstat(descriptor)
            if (opened.st_dev, opened.st_ino) != (initial.st_dev, initial.st_ino):
                raise ValueError(
                    "Owned staging parent changed while opening its anchor"
                )
            if os.path.lexists(self.root):
                raise FileExistsError(self.root)
            self._root_fd = self._new_directory(descriptor, self.root.name)
            node = os.fstat(self._root_fd)
            self._identity = node.st_dev, node.st_ino
            self._directories: dict[tuple[str, ...], tuple[int, int]] = {
                (): self._identity
            }
            self.validate_attachment()
        except BaseException:
            self.close()
            raise
        finally:
            os.close(descriptor)

    @staticmethod
    def _physical_directory(path: Path) -> None:
        if (
            not path.is_absolute()
            or path.resolve(strict=True) != path
            or any(member.is_symlink() for member in (path, *path.parents))
            or not path.is_dir()
        ):
            raise ValueError(
                "Owned staging directory is absent, redirected or nonordinary"
            )

    def validate_attachment(self) -> None:
        """Require the original open inode to remain at its declared staging path."""
        if self._root_fd < 0:
            raise ValueError("Owned staging writer is closed")
        self._physical_directory(self.root)
        node = self.root.stat(follow_symlinks=False)
        opened = os.fstat(self._root_fd)
        if (
            not stat.S_ISDIR(node.st_mode)
            or (node.st_dev, node.st_ino) != self._identity
            or (opened.st_dev, opened.st_ino) != self._identity
        ):
            raise ValueError("Owned staging directory identity changed")

    def validate_publication_attachment(self, root: Path) -> None:
        """Require the authored directory and file identities at either root name.

        This read-only check supports the atomic move from staging to a published
        path. It never retargets the writer or grants permission for later writes.
        """
        if self._root_fd < 0:
            raise ValueError("Owned staging writer is closed")
        self._physical_directory(root)
        node, opened = root.stat(follow_symlinks=False), os.fstat(self._root_fd)
        if (node.st_dev, node.st_ino) != self._identity or (
            opened.st_dev,
            opened.st_ino,
        ) != self._identity:
            raise ValueError("Published owned directory identity changed")
        if set(self._file_identities) != self._files:
            raise ValueError("Owned file publication contains incomplete writes")

        def directory(parts: tuple[str, ...]) -> int:
            descriptor = os.dup(self._root_fd)
            prefix: tuple[str, ...] = ()
            try:
                for component in parts:
                    prefix += (component,)
                    child = os.open(component, self._flags, dir_fd=descriptor)
                    os.close(descriptor)
                    descriptor = child
                    info = os.fstat(descriptor)
                    if (info.st_dev, info.st_ino) != self._directories.get(prefix):
                        raise ValueError(
                            "Owned publication child directory identity changed"
                        )
                return descriptor
            except BaseException:
                os.close(descriptor)
                raise

        for parts in sorted(self._directories):
            os.close(directory(parts))
        for name, identity in self._file_identities.items():
            parts = self._parts(name)
            descriptor = directory(parts[:-1])
            try:
                info = os.stat(parts[-1], dir_fd=descriptor, follow_symlinks=False)
                observed = (
                    info.st_dev,
                    info.st_ino,
                    info.st_size,
                    info.st_mtime_ns,
                    info.st_ctime_ns,
                )
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_nlink != 1
                    or observed != identity
                ):
                    raise ValueError("Owned publication file identity changed")
            finally:
                os.close(descriptor)
        self._physical_directory(root)
        node = root.stat(follow_symlinks=False)
        if (node.st_dev, node.st_ino) != self._identity:
            raise ValueError("Owned publication root attachment changed")

    def validate_closed_attachment(self, root: Path) -> None:
        """Require every attached file and directory to belong to this writer.

        This stronger opt-in seal refuses foreign additions before replacement
        recovery can move a whole tree. Existing attachment-only callers retain
        their established contract.
        """
        self.validate_publication_attachment(root)
        validate_regular_namespace(
            root,
            set(self._files),
            max_files=self._max_files,
            max_bytes=self._max_bytes,
            owned_directories={
                "/".join(parts) for parts in self._directories if parts
            },
        )
        self.validate_publication_attachment(root)

    @staticmethod
    def _parts(relative: str) -> tuple[str, ...]:
        if (
            type(relative) is not str
            or not relative
            or "\\" in relative
            or "\x00" in relative
        ):
            raise ValueError("Owned file path is not a canonical relative member")
        path = PurePosixPath(relative)
        if (
            path.is_absolute()
            or path.as_posix() != relative
            or not path.parts
            or ".." in path.parts
            or len(path.parts) > 32
        ):
            raise ValueError("Owned file path escapes its bounded relative namespace")
        return path.parts

    def _new_directory(self, parent: int, component: str) -> int:
        if self._directory_creations >= self._max_files * 32:
            raise ValueError("Private owned directory population exceeds its bound")
        self._directory_creations += 1
        private = ".owned-directory-" + secrets.token_hex(16)
        os.mkdir(private, self._directory_mode, dir_fd=parent)
        initial = os.stat(private, dir_fd=parent, follow_symlinks=False)
        descriptor = os.open(private, self._flags, dir_fd=parent)
        try:
            identity = initial.st_dev, initial.st_ino
            node = os.fstat(descriptor)
            if (node.st_dev, node.st_ino) != identity or os.listdir(descriptor):
                raise ValueError(
                    "Private owned directory identity or emptiness changed"
                )
            _rename_directory(parent, private, component)
            attached = os.stat(component, dir_fd=parent, follow_symlinks=False)
            if (
                not stat.S_ISDIR(attached.st_mode)
                or (attached.st_dev, attached.st_ino) != identity
                or os.listdir(descriptor)
            ):
                raise ValueError("Canonical owned directory attachment changed")
            return descriptor
        except BaseException:
            os.close(descriptor)
            raise

    def _directory(self, parts: tuple[str, ...], *, create: bool) -> int:
        self.validate_attachment()
        descriptor = os.dup(self._root_fd)
        prefix: tuple[str, ...] = ()
        try:
            for component in parts:
                prefix += (component,)
                if prefix not in self._directories:
                    if not create or len(self._directories) >= self._max_files * 32 + 1:
                        raise ValueError(
                            "Owned directory population exceeds its bounds"
                        )
                    child = self._new_directory(descriptor, component)
                else:
                    child = os.open(component, self._flags, dir_fd=descriptor)
                try:
                    self.validate_attachment()
                    node = os.fstat(child)
                    identity = node.st_dev, node.st_ino
                    if self._directories.get(prefix, identity) != identity:
                        raise ValueError("Owned child directory identity changed")
                    self._directories[prefix] = identity
                except BaseException:
                    os.close(child)
                    raise
                os.close(descriptor)
                descriptor = child
            return descriptor
        except BaseException:
            os.close(descriptor)
            raise

    def ensure_directory(self, relative: str) -> None:
        """Create one bounded owned directory, including empty source peers."""
        with self._write_lock:
            if self._writing:
                raise ValueError("Owned writes cannot be reentrant")
            self._writing = True
            try:
                descriptor = self._directory(self._parts(relative), create=True)
                os.close(descriptor)
                self.validate_attachment()
            finally:
                self._writing = False

    def write_bytes(self, relative: str, content: bytes) -> None:
        """Create one exclusive regular file beneath the owned directory descriptors."""
        with self._write_lock:
            if self._writing:
                raise ValueError("Owned writes cannot be reentrant")
            self._writing = True
            try:
                self._write_bytes(relative, content)
            finally:
                self._writing = False

    def write_chunks(self, relative: str, chunks: Iterable[bytes]) -> tuple[str, int]:
        """Stream immutable chunks into an owned file and return its digest and size.

        Each chunk is charged against the finite total budget before it is
        written. A refused stream retains incomplete private evidence, and the
        writer cannot seal it as a complete publication.
        """
        with self._write_lock:
            if self._writing:
                raise ValueError("Owned writes cannot be reentrant")
            self._writing = True
            try:
                return self._write_chunks(relative, chunks, sync=True)
            finally:
                self._writing = False

    def _write_bytes(self, relative: str, content: bytes) -> None:
        """Perform one write while holding this instance's admission lock."""
        if type(content) is not bytes:
            raise ValueError("Owned writes require an immutable byte buffer")
        if self._bytes + len(content) > self._max_bytes:
            raise ValueError("Owned staging writes exceed their finite budget")
        self._write_chunks(relative, (content,), sync=False)

    def _write_chunks(
        self, relative: str, chunks: Iterable[bytes], *, sync: bool
    ) -> tuple[str, int]:
        parts = self._parts(relative)
        if relative in self._files:
            raise FileExistsError(relative)
        if len(self._files) >= self._max_files:
            raise ValueError("Owned staging writes exceed their finite budget")
        directory = self._directory(parts[:-1], create=True)
        digest = hashlib.sha256()
        total = 0
        try:
            descriptor = os.open(
                parts[-1],
                os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                self._file_mode,
                dir_fd=directory,
            )
            try:
                node = os.fstat(descriptor)
                if not stat.S_ISREG(node.st_mode) or node.st_nlink != 1:
                    raise ValueError("Owned output is not an exclusive regular file")
                self._files.add(relative)
                for content in chunks:
                    if type(content) is not bytes:
                        raise ValueError("Owned writes require immutable byte chunks")
                    if self._bytes + len(content) > self._max_bytes:
                        raise ValueError(
                            "Owned staging writes exceed their finite budget"
                        )
                    self._bytes += len(content)
                    total += len(content)
                    digest.update(content)
                    remaining = memoryview(content)
                    while remaining:
                        count = os.write(descriptor, remaining)
                        if count <= 0:
                            raise OSError("Owned file write made no progress")
                        remaining = remaining[count:]
                if sync:
                    os.fsync(descriptor)
                written = os.fstat(descriptor)
                reread = hashlib.sha256()
                offset = 0
                while offset < total:
                    block = os.pread(
                        descriptor, min(1024 * 1024, total - offset), offset
                    )
                    if not block:
                        raise ValueError("Owned file changed during streamed readback")
                    reread.update(block)
                    offset += len(block)
                after_read = os.fstat(descriptor)
                if reread.digest() != digest.digest() or (
                    written.st_dev,
                    written.st_ino,
                    written.st_size,
                    written.st_mtime_ns,
                    written.st_ctime_ns,
                ) != (
                    after_read.st_dev,
                    after_read.st_ino,
                    after_read.st_size,
                    after_read.st_mtime_ns,
                    after_read.st_ctime_ns,
                ):
                    raise ValueError("Owned file changed during streamed readback")
                canonical = os.stat(parts[-1], dir_fd=directory, follow_symlinks=False)
                if (
                    not stat.S_ISREG(canonical.st_mode)
                    or canonical.st_nlink != 1
                    or written.st_nlink != 1
                    or (canonical.st_dev, canonical.st_ino)
                    != (written.st_dev, written.st_ino)
                    or canonical.st_size != total
                    or written.st_size != total
                ):
                    raise ValueError(
                        "Owned canonical file leaf identity or size changed"
                    )
                self._file_identities[relative] = (
                    written.st_dev,
                    written.st_ino,
                    written.st_size,
                    written.st_mtime_ns,
                    written.st_ctime_ns,
                )
            finally:
                os.close(descriptor)
        finally:
            os.close(directory)
        attached = self._directory(parts[:-1], create=False)
        os.close(attached)
        self.validate_attachment()
        return digest.hexdigest(), total

    def close(self) -> None:
        """Release the anchor even after a refusal; never remove another writer's data."""
        if self._root_fd >= 0:
            descriptor, self._root_fd = self._root_fd, -1
            os.close(descriptor)

    def __enter__(self) -> OwnedTreeWriter:
        """Return the live writer and its held ownership descriptor."""
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close descriptors while retaining authored and competing entries."""
        self.close()
