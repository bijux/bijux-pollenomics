"""Refused JUnit XML remains a recorded gate failure."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

from bijux_pollenomics.provenance.gates import run_recorded_gate
from bijux_pollenomics.provenance.gates.validation import _validate_passing_junit
from bijux_pollenomics.provenance.release_evidence import ReleaseEvidenceError
from bijux_pollenomics.provenance.release_evidence.recorded_gates import (
    _validate_passing_junit as validate_recorded_junit,
)

from .support import _input


@pytest.mark.parametrize(
    "payload",
    [
        b"<!DOCTYPE testsuite><testsuite/>",
        b'<!DOCTYPE testsuite [<!ENTITY e "x">]><testsuite>&e;</testsuite>',
        b"<testsuite>",
    ],
)
def test_junit_refusals_cross_both_domain_boundaries(
    tmp_path: Path, payload: bytes
) -> None:
    path = tmp_path / "results.xml"
    path.write_bytes(payload)
    with pytest.raises(ReleaseEvidenceError, match="junit_invalid"):
        _validate_passing_junit(path)
    with pytest.raises(ReleaseEvidenceError, match="invalid JUnit"):
        validate_recorded_junit(tmp_path, "results.xml")


def test_junit_valid_control_crosses_both_boundaries(tmp_path: Path) -> None:
    path = tmp_path / "results.xml"
    path.write_bytes(b'<testsuite tests="1"><testcase/></testsuite>')
    _validate_passing_junit(path)
    validate_recorded_junit(tmp_path, "results.xml")


@pytest.mark.parametrize(
    "payload",
    [
        "<!DOCTYPE testsuite><testsuite/>",
        '<!DOCTYPE testsuite [<!ENTITY e "x">]><testsuite>&e;</testsuite>',
        "<testsuite>",
    ],
)
def test_recorded_runner_persists_refusal(tmp_path: Path, payload: str) -> None:
    _input(tmp_path)
    junit = "artifacts/gates/results.xml"
    record = run_recorded_gate(
        tmp_path,
        gate_id="invalid-xml",
        argv=[
            sys.executable,
            "-c",
            "from pathlib import Path; import sys; Path(sys.argv[1]).write_text(sys.argv[2])",
            junit,
            payload,
        ],
        environment={"PYTHONIOENCODING": "utf-8"},
        input_paths=["inputs/source.txt"],
        artifacts_directory="artifacts/gates",
        junit_path=junit,
    )
    assert record["status"] == "FAIL"
    assert record["reason_code"] == "junit_invalid"
    assert (
        json.loads((tmp_path / "artifacts/gates/invalid-xml.json").read_bytes())
        == record
    )
