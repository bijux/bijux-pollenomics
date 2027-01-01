"""Native reference setup retains bounded tool-probe failures."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.atlas_media.process_execution import CompletedCommand
from bijux_pollenomics_dev.lra_validation import live_reference


@pytest.mark.parametrize(("exit_code", "timeout"), [(124, True), (3, False)])
def test_fortran_probe_failure_is_bounded_and_recorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, exit_code: int, timeout: bool
) -> None:
    repository = tmp_path / "repository"
    lock = repository / "configs/ci/lra-r-source-lock.v1.json"
    lock.parent.mkdir(parents=True)
    lock.write_text(
        json.dumps(
            {
                "reference": {"repository_path": "reference.txt"},
                "runtime_policy": {"r_version": "4.0"},
                "base_packages": {},
            }
        ),
        encoding="utf-8",
    )
    (repository / "reference.txt").write_bytes(b"reference")
    source = repository / "replay.py"
    source.write_bytes(b"source")
    monkeypatch.setattr(live_reference, "__file__", str(source))
    rscript = repository / "Rscript"
    rscript.write_bytes(b"Rscript")
    output = tmp_path / "output"
    calls: list[tuple[tuple[str, ...], float]] = []

    def run(
        command: tuple[str, ...], *, cwd: Path, timeout_seconds: float
    ) -> CompletedCommand:
        calls.append((command, timeout_seconds))
        assert cwd == output
        if len(calls) == 1:
            stdout, timed_out, code = b"", False, 0
        elif len(calls) == 2:
            stdout, timed_out, code = b"4.0", False, 0
        else:
            stdout, timed_out, code = b"partial", timeout, exit_code
        return CompletedCommand(
            command,
            code,
            stdout,
            b"diagnostic",
            0.1,
            timed_out,
            "term" if timed_out else "not_required",
        )

    monkeypatch.setattr(live_reference, "run_bounded_argv", run)
    with pytest.raises(RuntimeError, match="fortran-runtime"):
        live_reference.execute(
            repository, output, repository / "R", rscript, repository / "fortran"
        )

    assert calls[-1][1] == 30
    assert calls[-1][0][-1] == "-print-file-name=libgfortran.dylib"
    receipt = json.loads((output / "receipt.json").read_bytes())
    assert receipt["status"] == "failed"
    assert receipt["commands"][-1]["timed_out"] is timeout
    assert receipt["commands"][-1]["exit_code"] == exit_code
    assert (output / "fortran-runtime.stdout.log").read_bytes() == b"partial"
    assert (output / "fortran-runtime.stderr.log").read_bytes() == b"diagnostic"
