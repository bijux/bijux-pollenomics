"""Bounded input trees count unique source bytes and read actual opened files."""

import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.core.filesystem.regular_inputs import BoundedInputTree


def test_aggregate_and_member_limits_precede_buffering(tmp_path: Path) -> None:
    (tmp_path / "a").write_bytes(b"123")
    (tmp_path / "b").write_bytes(b"456")
    with pytest.raises(ValueError, match="budget|bound"):
        BoundedInputTree(tmp_path, max_bytes=5, max_files=2)
    with pytest.raises(ValueError, match="budget|bound"):
        BoundedInputTree(tmp_path, max_bytes=6, max_files=1)
    with BoundedInputTree(tmp_path, max_bytes=6, max_files=2) as tree:
        assert tree.read(tmp_path / "a") == b"123"
        assert tree.read(tmp_path / "a") == b"123"
        assert tree.read(tmp_path / "b") == b"456"
        tree.validate()


def test_actual_growth_reads_only_declared_bytes_and_sentinel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "body"
    source.write_bytes(b"x")
    with BoundedInputTree(tmp_path, max_bytes=3, max_files=1) as tree:
        original = os.read
        calls: list[tuple[int, int]] = []

        def growing(descriptor: int, size: int) -> bytes:
            source.write_bytes(b"x" * 10000)
            result = original(descriptor, size)
            calls.append((size, len(result)))
            return result

        monkeypatch.setattr(os, "read", growing)
        with pytest.raises(ValueError, match="growth|bound|changed"):
            tree.read(source)
        assert calls == [(2, 2)]


def test_substituted_fifo_opens_nonblocking_and_closes_before_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "body"
    source.write_bytes(b"x")
    opening = os.open
    descriptors: list[int] = []
    with BoundedInputTree(tmp_path, max_bytes=1, max_files=1) as tree:

        def fifo(path: Any, flags: int, *args: Any, **kwargs: Any) -> int:
            if str(path) == "body":
                source.unlink()
                os.mkfifo(source)
            result = opening(path, flags, *args, **kwargs)
            if str(path) == "body":
                assert flags & os.O_NONBLOCK
                descriptors.append(result)
            return result

        monkeypatch.setattr(os, "open", fifo)
        with pytest.raises(ValueError, match="regular|changed|identity"):
            tree.read(source)
    assert len(descriptors) == 1
    for descriptor in descriptors:
        with pytest.raises(OSError):
            os.fstat(descriptor)


def test_dependency_seam_receives_exact_verified_buffer_with_one_real_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.core.filesystem.regular_inputs import read_regular_file

    source = tmp_path / "body"
    source.write_bytes(b"source")
    opening = os.open
    actual: list[int] = []

    def counted(path: Any, flags: int, *args: Any, **kwargs: Any) -> int:
        descriptor = opening(path, flags, *args, **kwargs)
        if str(path) == "body":
            actual.append(descriptor)
        return descriptor

    with BoundedInputTree(tmp_path, max_bytes=6, max_files=1) as tree:
        monkeypatch.setattr(os, "open", counted)
        assert (
            tree.read_with(source, lambda path: read_regular_file(path, max_bytes=6))
            == b"source"
        )
    assert len(actual) == 1
    with pytest.raises(OSError):
        os.fstat(actual[0])


def test_input_digest_pin_survives_a_legal_size_rewrite(tmp_path: Path) -> None:
    source = tmp_path / "body"
    source.write_bytes(b"owned")
    with BoundedInputTree(tmp_path, max_bytes=5, max_files=1) as tree:
        assert tree.read(source) == b"owned"
        source.write_bytes(b"other")
        with pytest.raises(ValueError, match="identity|changed"):
            tree.read(source)


def test_copied_callback_context_cannot_reuse_a_completed_verified_buffer(
    tmp_path: Path,
) -> None:
    from contextvars import copy_context

    from bijux_pollenomics.core.filesystem.regular_inputs import read_regular_file

    source = tmp_path / "body"
    source.write_bytes(b"first")
    contexts = []
    with BoundedInputTree(tmp_path, max_bytes=5, max_files=1) as tree:

        def callback(path: Path) -> bytes:
            contexts.append(copy_context())
            return read_regular_file(path, max_bytes=5)

        assert tree.read_with(source, callback) == b"first"
    source.write_bytes(b"other")
    assert contexts[0].run(read_regular_file, source, max_bytes=5) == b"other"


@pytest.mark.parametrize("refused", [False, True])
def test_completed_inventory_releases_scratch_without_cyclic_collection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, refused: bool
) -> None:
    from collections.abc import Iterator
    from contextlib import contextmanager
    import gc
    import weakref

    source = tmp_path / "body"
    source.write_bytes(b"retained")
    (tmp_path / "metadata").write_bytes(b"{}")
    names: list[weakref.ReferenceType[str]] = []
    scanning = os.scandir
    opening = os.open
    body_descriptors: list[int] = []

    class ObservedName(str):
        def __new__(cls, value: str) -> "ObservedName":
            name = super().__new__(cls, value)
            names.append(weakref.ref(name))
            return name

        def __radd__(self, prefix: str) -> "ObservedName":
            return type(self)(prefix + str(self))

    class ObservedEntry:
        def __init__(self, entry: os.DirEntry[str]) -> None:
            self.original = entry
            self.name = ObservedName(entry.name)

        def stat(self, *, follow_symlinks: bool = True) -> os.stat_result:
            return self.original.stat(follow_symlinks=follow_symlinks)

    @contextmanager
    def observed_scan(descriptor: int) -> Iterator[Iterator[ObservedEntry]]:
        with scanning(descriptor) as entries:
            yield (ObservedEntry(entry) for entry in entries)

    def counted_open(path: Any, flags: int, *args: Any, **kwargs: Any) -> int:
        descriptor = opening(path, flags, *args, **kwargs)
        if str(path) == "body" and not flags & os.O_DIRECTORY:
            body_descriptors.append(descriptor)
        return descriptor

    with BoundedInputTree(tmp_path, max_bytes=10, max_files=2) as tree:
        if refused:
            (tmp_path / "unexpected").write_bytes(b"foreign")
        monkeypatch.setattr(os, "scandir", observed_scan)
        monkeypatch.setattr(os, "open", counted_open)
        enabled = gc.isenabled()
        gc.disable()
        try:
            for _ in range(32):
                if refused:
                    with pytest.raises(ValueError, match="budget"):
                        tree.check()
                else:
                    tree.check()
                    assert tree.read(source, max_bytes=8) == b"retained"
                    tree.check()
            assert names
            assert all(reference() is None for reference in names)
        finally:
            if enabled:
                gc.enable()
    assert len(body_descriptors) == (0 if refused else 32)
    for descriptor in body_descriptors:
        with pytest.raises(OSError):
            os.fstat(descriptor)


def test_streamed_input_checks_attachment_after_short_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os

    source = tmp_path / "source"
    source.write_bytes(b"abcd")
    original_read = os.read

    def short_read(descriptor: int, count: int) -> bytes:
        return original_read(descriptor, min(count, 1))

    monkeypatch.setattr(os, "read", short_read)
    with BoundedInputTree(tmp_path, max_bytes=8, max_files=2) as tree:
        assert b"".join(tree.iter_chunks(source)) == b"abcd"
        tree.validate()


def test_streamed_input_refuses_same_size_mutation_during_iteration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os

    source = tmp_path / "source"
    source.write_bytes(b"abcd")
    original_read = os.read

    def short_read(descriptor: int, count: int) -> bytes:
        return original_read(descriptor, min(count, 1))

    monkeypatch.setattr(os, "read", short_read)
    with BoundedInputTree(tmp_path, max_bytes=8, max_files=2) as tree:
        chunks = tree.iter_chunks(source)
        assert next(chunks) == b"a"
        source.write_bytes(b"wxyz")
        with pytest.raises(ValueError, match="identity|digest"):
            list(chunks)
