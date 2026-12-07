"""A changing executable cannot extend source validation or staging forever."""

import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.lra_validation.development_design import (
    DevelopmentDesignError,
    validate_attempt_against_design,
    validate_development_design,
)
from bijux_pollenomics_dev.lra_validation.experiment_ledger import (
    ExperimentLedgerError,
    read_development_attempts,
)
from bijux_pollenomics_dev.lra_validation.trial_runner import run_development_trial

from .test_trial_runner import _plan


@pytest.mark.parametrize("phase", ["validation", "freeze"])
@pytest.mark.parametrize("change", ["growth", "truncation"])
def test_growth_is_refused_without_reading_or_copying_unbounded_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, phase: str, change: str
) -> None:
    executable = tmp_path / "executable"
    original = b"#!/bin/sh\nexit 0\n"
    executable.write_bytes(original)
    executable.chmod(0o700)
    plan = _plan(tmp_path, run_id=phase, command=[str(executable)])
    source_inode = executable.stat().st_ino
    read = os.read
    write = os.write
    state = {"eof": 0, "grown": False, "source_bytes": 0, "written_bytes": 0}

    def growing_read(fd: int, amount: int) -> bytes:
        result = read(fd, amount)
        try:
            is_source = os.fstat(fd).st_ino == source_inode
        except OSError:
            is_source = False
        if is_source:
            state["source_bytes"] += len(result)
            if not result:
                state["eof"] += 1
            trigger = phase == "validation" or state["eof"] >= 1
            if result and trigger and not state["grown"]:
                state["grown"] = True
                if change == "growth":
                    with executable.open("ab") as stream:
                        stream.write(b"x" * 8192)
                else:
                    executable.write_bytes(b"")
        return result

    def counted_write(fd: int, content: memoryview) -> int:
        result = write(fd, content)
        state["written_bytes"] += result
        return result

    monkeypatch.setattr(os, "read", growing_read)
    monkeypatch.setattr(os, "write", counted_write)
    if phase == "validation":
        with pytest.raises(ExperimentLedgerError):
            run_development_trial(plan)
        assert state["source_bytes"] <= len(original) + 1
    else:
        assert run_development_trial(plan) == 2
        assert state["written_bytes"] <= len(original)
        assert not (tmp_path / "ledger" / phase / ".development-executable").exists()
        result = read_development_attempts(tmp_path / "ledger")[0]["result"]
        assert result["status"] == "failed"
        assert result["reason_code"] == "executable_identity_changed_before_launch"
    assert state["grown"]


@pytest.mark.parametrize("change", ["growth", "truncation"])
def test_direct_design_validation_refuses_changed_executable_with_bounded_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    executable = tmp_path / "executable"
    original = b"#!/bin/sh\nexit 0\n"
    executable.write_bytes(original)
    plan = _plan(tmp_path, run_id=change, command=[str(executable)])
    spec = plan["spec"]
    binding = spec["development_design"]
    design = validate_development_design(
        binding["canonical_design_json"], binding["design_sha256"]
    )
    inode = executable.stat().st_ino
    original_open = Path.open
    original_read = os.read
    state = {"changed": False, "bytes": 0}

    def observe(block: bytes) -> bytes:
        state["bytes"] += len(block)
        if block and not state["changed"]:
            state["changed"] = True
            if change == "growth":
                with original_open(executable, "ab") as stream:
                    stream.write(b"x" * 8192)
            else:
                with original_open(executable, "wb"):
                    pass
        return block

    class TracedStream:
        def __init__(self, stream: Any) -> None:
            self.stream = stream

        def __enter__(self) -> "TracedStream":
            self.stream.__enter__()
            return self

        def __exit__(self, *args: Any) -> object:
            return self.stream.__exit__(*args)

        def fileno(self) -> int:
            return int(self.stream.fileno())

        def read(self, count: int) -> bytes:
            return observe(self.stream.read(count))

    def traced_open(path: Path, *args: Any, **kwargs: Any) -> Any:
        stream = original_open(path, *args, **kwargs)
        return TracedStream(stream) if path == executable else stream

    def traced_read(fd: int, count: int) -> bytes:
        block = original_read(fd, count)
        return observe(block) if os.fstat(fd).st_ino == inode else block

    monkeypatch.setattr(Path, "open", traced_open)
    monkeypatch.setattr(os, "read", traced_read)
    with pytest.raises(
        DevelopmentDesignError, match="declared_executable_digest_mismatch"
    ):
        validate_attempt_against_design(design, spec)
    assert state["changed"]
    assert state["bytes"] <= len(original) + 1
