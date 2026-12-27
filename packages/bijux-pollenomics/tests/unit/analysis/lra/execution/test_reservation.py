"""Persistent local cache locks preserve foreign evidence and process ownership."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution.reservation import cache_reservation
from bijux_pollenomics.core.filesystem import DirectoryAnchor


def test_process_lock_busy_crash_and_reacquire(tmp_path: Path) -> None:
    program = """
import sys, time
from pathlib import Path
from bijux_pollenomics.core.filesystem import DirectoryAnchor
from bijux_pollenomics.analysis.lra.execution.reservation import cache_reservation
with DirectoryAnchor(Path(sys.argv[1])) as anchor:
    with cache_reservation(anchor, '.key.cache.lock', 'key', create=True):
        print('held', flush=True)
        time.sleep(30)
"""
    process = subprocess.Popen(
        [sys.executable, "-u", "-c", program, str(tmp_path)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdout is not None
        assert process.stdout.readline().strip() == "held"
        with DirectoryAnchor(tmp_path) as anchor:
            with (
                pytest.raises(LRARefusal, match="key") as error,
                cache_reservation(anchor, ".key.cache.lock", "key", create=True),
            ):
                pass
            assert error.value.reason_code == "lra_cache_busy"
        marker = tmp_path / ".key.cache.lock"
        with pytest.raises(FileExistsError):
            os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        initial = marker.read_bytes()
        process.kill()
        process.wait(timeout=10)
        with (
            DirectoryAnchor(tmp_path) as anchor,
            cache_reservation(anchor, ".key.cache.lock", "key", create=True),
        ):
            assert marker.read_bytes() == initial
        assert marker.read_bytes() == initial
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)
        if process.stdout is not None:
            process.stdout.close()
        if process.stderr is not None:
            process.stderr.close()


@pytest.mark.parametrize("original", [b"", b"other owner"])
def test_unknown_legacy_lock_is_never_rewritten(
    tmp_path: Path, original: bytes
) -> None:
    marker = tmp_path / ".key.cache.lock"
    marker.write_bytes(original)
    with (
        DirectoryAnchor(tmp_path) as anchor,
        pytest.raises(LRARefusal) as error,
        cache_reservation(anchor, marker.name, "key", create=True),
    ):
        pass
    assert error.value.reason_code == "lra_cache_busy"
    assert marker.read_bytes() == original


def test_symlink_lock_is_not_followed(tmp_path: Path) -> None:
    target = tmp_path / "foreign"
    target.write_bytes(b"foreign")
    marker = tmp_path / ".key.cache.lock"
    marker.symlink_to(target)
    with (
        DirectoryAnchor(tmp_path) as anchor,
        pytest.raises(LRARefusal) as error,
        cache_reservation(anchor, marker.name, "key", create=True),
    ):
        pass
    assert error.value.reason_code == "lra_cache_busy"
    assert marker.is_symlink()
    assert target.read_bytes() == b"foreign"
