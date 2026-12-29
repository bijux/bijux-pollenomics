"""Verify that independently run formal checks cannot publish partial success."""

import os
from pathlib import Path
import subprocess

import pytest
import yaml

from bijux_pollenomics_dev.ci.formal import gate


def test_failed_validator_invalidates_both_old_receipts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    audit = tmp_path / ".formal-gate-audits.json"
    candidate = tmp_path / ".formal-gate-axioms.json"
    audit.write_text('{"status":"passed"}')
    candidate.write_text('{"status":"passed"}')

    def fail(*args: object, **kwargs: object) -> None:
        raise subprocess.CalledProcessError(1, ["validator"])

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(subprocess.CalledProcessError):
        gate.run_axiom_stage(tmp_path, candidate=True)
    assert '"running"' in audit.read_text()
    assert '"running"' in candidate.read_text()


def test_axiom_candidate_never_records_a_complete_audit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    audit = gate.Audit("Tests/Example.lean", "Example.theorem", "example.txt")
    monkeypatch.setattr(gate, "AUDITS", (audit,))
    monkeypatch.setattr(gate, "validate_audits", lambda *args: None)
    monkeypatch.setattr(gate, "validate_build_receipt", lambda *args: None)
    for name in (
        "Pollenomics/Data/Pairing.lean",
        "Tests/Data/PairingAudit.lean",
        ".lake/build/bin/pairing-checker",
        ".formal-gate-build.json",
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture")

    def run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            command, 0, "'Example.theorem' does not depend on any axioms\n", ""
        )

    monkeypatch.setattr(subprocess, "run", run)
    gate.run_audits(tmp_path, tmp_path, candidate=True)
    assert '"passed"' in (tmp_path / ".formal-gate-axioms.json").read_text()
    assert '"running"' in (tmp_path / ".formal-gate-audits.json").read_text()


def test_workflow_publishes_audit_only_after_both_checks() -> None:
    workflow = yaml.load(
        (gate.ROOT / ".github/workflows/lra-exact-inputs.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    jobs = workflow["jobs"]
    assert jobs["proof-lint"]["needs"] == "proof-build"
    assert jobs["proof-axioms"]["needs"] == "proof-build"
    assert jobs["audited-proof"]["needs"] == ["proof-lint", "proof-axioms"]
    assert "always()" not in jobs["audited-proof"].get("if", "")
    assert "audited-proof" in jobs["exact-inputs"]["needs"]
    lint = "\n".join(step.get("run", "") for step in jobs["proof-lint"]["steps"])
    axioms = "\n".join(step.get("run", "") for step in jobs["proof-axioms"]["steps"])
    assert "gate lint-shard-transferred" in lint
    assert "gate axioms-shard-transferred" in axioms
    assert "--audit-manifest" in lint and "--audit-manifest" in axioms
    for name in ("proof-lint", "proof-axioms"):
        assert jobs[name]["strategy"]["fail-fast"] == "false"
        assert jobs[name]["strategy"]["matrix"]["shard"] == ["0", "1"]
    assert "--shard-count 2" in lint and "--shard-count 2" in axioms
    for name, prefix in (
        ("proof-lint", "formal-source-candidate-"),
        ("proof-axioms", "formal-axiom-candidate-"),
    ):
        steps = jobs[name]["steps"]
        assert all(step.get("continue-on-error", "false") == "false" for step in steps)
        assert any(
            step.get("with", {}).get("name") == prefix + "${{ matrix.shard }}"
            for step in steps
        )
    join = "\n".join(step.get("run", "") for step in jobs["audited-proof"]["steps"])
    assert "bijux_pollenomics_dev.ci.formal.audit_shards" in join
    assert all(
        step.get("with", {}).get("name") != "formal-audit"
        for step in jobs["proof-axioms"]["steps"]
    )
    assert any(
        step.get("with", {}).get("name") == "formal-audit"
        for step in jobs["audited-proof"]["steps"]
    )


def test_consumers_require_the_completed_audit() -> None:
    workflow = yaml.load(
        (gate.ROOT / ".github/workflows/lra-exact-inputs.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    for name in ("reference-collection", "consumer-shards", "packed-consumer-shards"):
        job = workflow["jobs"][name]
        assert {"proof-build", "audited-proof"} <= set(job["needs"])
        assert "always()" not in job.get("if", "")
        assert job.get("continue-on-error", "false") == "false"


def test_consumer_binding_refuses_missing_or_mismatched_audit(tmp_path: Path) -> None:
    action = yaml.load(
        (
            gate.ROOT / ".github/actions/formal-consumer-environment/action.yml"
        ).read_text(),
        Loader=yaml.BaseLoader,
    )
    check = next(
        step["run"]
        for step in action["runs"]["steps"]
        if step.get("name") == "Bind the completed audit to the restored proof"
    )
    proof = tmp_path / "artifacts/lra-input-proof"
    audit = tmp_path / "artifacts/formal-audit-download"
    proof.mkdir(parents=True)
    audit.mkdir(parents=True)
    (proof / ".formal-gate-build.json").write_text("proof")

    def run() -> int:
        return subprocess.run(
            ["bash", "-c", check], cwd=tmp_path, capture_output=True
        ).returncode

    assert run() != 0
    (audit / "build.json").write_text("different")
    (audit / "audit.json").write_text("audit")
    assert run() != 0
    (audit / "build.json").write_text("proof")
    assert run() == 0
    assert (proof / ".formal-gate-audits.json").read_text() == "audit"


@pytest.mark.parametrize("result", ["failure", "cancelled", "skipped", ""])
@pytest.mark.parametrize(
    "field", ["BUILD_RESULT", "AUDIT_RESULT", "CONSUMER_RESULT", "REFERENCE_RESULT"]
)
def test_actual_aggregate_refuses_unsuccessful_or_missing_job(
    field: str, result: str
) -> None:
    workflow = yaml.load(
        (gate.ROOT / ".github/workflows/lra-exact-inputs.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    check = workflow["jobs"]["exact-inputs"]["steps"][0]["run"]
    results = dict.fromkeys(
        ("BUILD_RESULT", "AUDIT_RESULT", "CONSUMER_RESULT", "REFERENCE_RESULT"),
        "success",
    )
    assert (
        subprocess.run(["bash", "-c", check], env={**os.environ, **results}).returncode
        == 0
    )
    results[field] = result
    assert (
        subprocess.run(["bash", "-c", check], env={**os.environ, **results}).returncode
        != 0
    )
