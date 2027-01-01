"""Git metadata checks must bound waiting without hiding their failure evidence."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.abborrtjarnen_age_ppe import (
    producer,
)


@pytest.fixture
def controlled_git(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Replace Git with a disposable process whose selected command can stall."""
    executable = tmp_path / "git"
    executable.write_text(
        "#!/bin/sh\n"
        'if [ "$3" = "$TEST_TIMEOUT_PHASE" ]; then\n'
        "  printf 'pending\\n'\n"
        "  printf 'waiting\\n' >&2\n"
        "  exec /bin/sleep 2\n"
        "fi\n"
        'if [ "$3" = "$TEST_ERROR_PHASE" ]; then\n'
        "  printf 'invalid\\n' >&2\n"
        "  exit 7\n"
        "fi\n"
        'if [ "$3" = rev-parse ]; then printf "1234567890\\n"; fi\n',
        encoding="utf-8",
    )
    executable.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    monkeypatch.setattr(producer, "__file__", str(tmp_path / "producer.py"))
    monkeypatch.setattr(
        producer.inspect, "getfile", lambda _: str(tmp_path / "module.py")
    )
    monkeypatch.setattr(producer, "_GIT_METADATA_TIMEOUT_SECONDS", 0.5)
    return tmp_path


def test_source_revision_returns_the_successful_git_identity(
    controlled_git: Path,
) -> None:
    assert producer.source_revision(controlled_git) == "1234567890"


@pytest.mark.parametrize("phase", ["rev-parse", "ls-files", "diff"])
def test_source_revision_preserves_timeout_output(
    controlled_git: Path, monkeypatch: pytest.MonkeyPatch, phase: str
) -> None:
    monkeypatch.setenv("TEST_TIMEOUT_PHASE", phase)
    with pytest.raises(subprocess.TimeoutExpired) as captured:
        producer.source_revision(controlled_git)
    assert captured.value.output == b"pending\n"
    assert captured.value.stderr == b"waiting\n"


@pytest.mark.parametrize("phase", ["rev-parse", "ls-files", "diff"])
def test_source_revision_preserves_nonzero_exit(
    controlled_git: Path, monkeypatch: pytest.MonkeyPatch, phase: str
) -> None:
    monkeypatch.setenv("TEST_ERROR_PHASE", phase)
    with pytest.raises(subprocess.CalledProcessError) as captured:
        producer.source_revision(controlled_git)
    assert captured.value.returncode == 7
    assert captured.value.stderr in ("invalid\n", b"invalid\n")
