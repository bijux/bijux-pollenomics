"""Keep installed-runtime hardlinks separate from scientific-source reads."""

from dataclasses import replace
import os
from pathlib import Path

import pytest

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_plates import (
    products,
    runtime_files,
)

ROOT = Path(__file__).resolve().parents[5]


def test_hardlinked_runtime_bytes_are_captured_but_native_reader_stays_strict(
    tmp_path: Path,
) -> None:
    source = tmp_path / "installed.py"
    source.write_bytes(b"runtime control")
    alias = tmp_path / "installer-cache.py"
    os.link(source, alias)
    assert source.stat().st_nlink == 2
    assert runtime_files.read_runtime_file(source, max_bytes=100) == source.read_bytes()
    with pytest.raises(ValueError):
        read_regular_file(source, max_bytes=100)


def test_hardlink_alias_mutation_during_capture_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "installed.py"
    source.write_bytes(b"stable")
    alias = tmp_path / "cache.py"
    os.link(source, alias)
    read = os.read
    changed = False

    def mutate(descriptor: int, size: int) -> bytes:
        nonlocal changed
        data = read(descriptor, size)
        if not changed:
            changed = True
            alias.write_bytes(b"mutate")
        return data

    monkeypatch.setattr(os, "read", mutate)
    with pytest.raises(ValueError, match="changed during capture"):
        runtime_files.read_runtime_file(source, max_bytes=100)


@pytest.mark.parametrize("kind", ["symlink", "directory", "fifo", "oversize"])
def test_nonregular_redirected_or_oversize_runtime_refuses(
    tmp_path: Path, kind: str
) -> None:
    source = tmp_path / "runtime.py"
    if kind == "symlink":
        target = tmp_path / "target.py"
        target.write_bytes(b"owned")
        source.symlink_to(target)
    elif kind == "directory":
        source.mkdir()
    elif kind == "fifo":
        os.mkfifo(source)
    else:
        source.write_bytes(b"too large")
    with pytest.raises(ValueError, match="runtime file"):
        runtime_files.read_runtime_file(source, max_bytes=4)


def test_runtime_snapshot_recheck_uses_hardlink_admitting_reader(
    tmp_path: Path,
) -> None:
    pytest.importorskip("pypdf")
    owners = products.capture_owners(ROOT)
    source = tmp_path / "installed.py"
    source.write_bytes(b"stable")
    alias = tmp_path / "cache.py"
    os.link(source, alias)
    owners = replace(owners, runtime_snapshots=((source, b"stable"),))
    owners.assert_unchanged()
    alias.write_bytes(b"mutate")
    with pytest.raises(ValueError, match="producer or runtime contract changed"):
        owners.assert_unchanged()


def test_native_and_runtime_snapshot_sets_remain_separate() -> None:
    pdf = pytest.importorskip("pypdf")
    owners = products.capture_owners(ROOT)
    pdf_root = Path(pdf.__file__).resolve().parent
    assert owners.runtime_snapshots
    assert all(path.is_relative_to(pdf_root) for path, _ in owners.runtime_snapshots)
    assert not any(path.is_relative_to(pdf_root) for path, _ in owners.snapshots)
