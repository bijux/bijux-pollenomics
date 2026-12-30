"""Symlink-safe and atomic gate-evidence publication."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import ExitStack, contextmanager, suppress
import os
from pathlib import Path
import stat
import tempfile

from ...core.filesystem.anchors import DirectoryAnchor, identity
from ..release_evidence import ReleaseEvidenceError
from .validation import _relative_parts

try:
    import fcntl
except ImportError:  # pragma: no cover - unsupported platforms refuse the lease
    fcntl = None  # type: ignore[assignment]


def _prepare_artifacts_directory(root: Path, relative_path: str) -> Path:
    parts = _relative_parts(relative_path)
    if not parts or parts[0] != "artifacts":
        raise ReleaseEvidenceError("gate evidence must be under artifacts/")
    current = root
    for part in parts:
        current = current / part
        try:
            mode = current.lstat().st_mode
        except FileNotFoundError:
            with suppress(FileExistsError):
                current.mkdir(mode=0o755)
            mode = current.lstat().st_mode
        if stat.S_ISLNK(mode) or not stat.S_ISDIR(mode):
            raise ReleaseEvidenceError(
                f"unsafe gate artifacts directory: {relative_path}"
            )
    return current


def _artifact_member(
    root: Path, directory: Path, relative_path: str, field: str
) -> Path:
    parts = _relative_parts(relative_path)
    path = root.joinpath(*parts)
    try:
        path.relative_to(directory)
    except ValueError as error:
        raise ReleaseEvidenceError(
            f"{field} must be inside the gate artifacts directory"
        ) from error
    current = root
    for part in parts[:-1]:
        current = current / part
        try:
            mode = current.lstat().st_mode
        except FileNotFoundError as error:
            raise ReleaseEvidenceError(f"{field} parent does not exist") from error
        if stat.S_ISLNK(mode) or not stat.S_ISDIR(mode):
            raise ReleaseEvidenceError(f"unsafe {field}")
    if path.exists() or path.is_symlink():
        raise ReleaseEvidenceError(f"{field} must not reuse existing evidence")
    return path


def _junit_location(
    root: Path, *, artifacts_directory: str, junit_path: str
) -> tuple[Path, Path]:
    root = root.resolve(strict=True)
    directory_parts = _relative_parts(artifacts_directory)
    if not directory_parts or directory_parts[0] != "artifacts":
        raise ReleaseEvidenceError("gate artifacts directory must be under artifacts/")
    directory = root.joinpath(*directory_parts)
    junit = root.joinpath(*_relative_parts(junit_path))
    if directory not in junit.parents:
        raise ReleaseEvidenceError(
            "JUnit path must be inside the gate artifacts directory"
        )
    return directory, junit


@contextmanager
def reserve_gate_output(
    root: Path, *, artifacts_directory: str, junit_path: str | None
) -> Iterator[None]:
    """Hold the output and JUnit directories from cleanup through recording."""
    if junit_path is None:
        parts = _relative_parts(artifacts_directory)
        if not parts or parts[0] != "artifacts":
            raise ReleaseEvidenceError("gate evidence must be under artifacts/")
        directory = root.joinpath(*parts)
        junit_parent = directory
    else:
        directory, junit = _junit_location(
            root, artifacts_directory=artifacts_directory, junit_path=junit_path
        )
        junit_parent = junit.parent
    if fcntl is None:
        raise ReleaseEvidenceError("exclusive JUnit output requires advisory locking")
    with ExitStack() as stack:
        try:
            owners = [stack.enter_context(DirectoryAnchor(directory, create=True))]
            if junit_parent != directory:
                owners.append(stack.enter_context(DirectoryAnchor(junit_parent)))
        except ValueError as error:
            raise ReleaseEvidenceError("unsafe JUnit parent directory") from error
        for owner in owners:
            try:
                fcntl.flock(owner.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                owner.check()
            except BlockingIOError as error:
                raise ReleaseEvidenceError(
                    "verification output is already reserved"
                ) from error
            except (OSError, ValueError) as error:
                raise ReleaseEvidenceError(
                    "cannot reserve verification output"
                ) from error
        yield
        try:
            for owner in owners:
                owner.check()
        except ValueError as error:
            raise ReleaseEvidenceError(
                "verification output attachment changed"
            ) from error


def remove_previous_junit(
    root: Path, *, artifacts_directory: str, junit_path: str
) -> None:
    """Remove a previous regular JUnit output through its held parent directory."""
    _, junit = _junit_location(
        root, artifacts_directory=artifacts_directory, junit_path=junit_path
    )
    try:
        anchor = DirectoryAnchor(junit.parent)
    except ValueError as error:
        if isinstance(error.__cause__, FileNotFoundError):
            return
        raise ReleaseEvidenceError("unsafe JUnit parent directory") from error
    try:
        with anchor:
            try:
                before = os.stat(junit.name, dir_fd=anchor.fd, follow_symlinks=False)
            except FileNotFoundError:
                return
            if not stat.S_ISREG(before.st_mode):
                raise ReleaseEvidenceError("existing JUnit path is not a regular file")
            anchor.check()
            current = os.stat(junit.name, dir_fd=anchor.fd, follow_symlinks=False)
            if identity(current) != identity(before):
                raise ReleaseEvidenceError("existing JUnit identity changed")
            # Use the held descriptor even if the path is redirected after the check.
            os.unlink(junit.name, dir_fd=anchor.fd)
            anchor.check()
    except ReleaseEvidenceError:
        raise
    except ValueError as error:
        raise ReleaseEvidenceError("JUnit parent directory changed") from error


def _temporary_path(directory: Path, name: str) -> Path:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{name}.", suffix=".writing", dir=directory
    )
    os.close(descriptor)
    return Path(temporary_name)


def _atomic_replace(destination: Path, payload: bytes) -> None:
    temporary = _temporary_path(destination.parent, destination.name)
    try:
        with temporary.open("wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
            os.fchmod(stream.fileno(), 0o644)
        os.replace(temporary, destination)
        _fsync_directory(destination.parent)
    finally:
        if temporary.exists():
            temporary.unlink()


def _fsync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
