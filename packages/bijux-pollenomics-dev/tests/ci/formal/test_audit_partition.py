"""Verify that independently run formal checks cannot publish partial success."""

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
    assert "gate lint-transferred" in lint
    assert "gate axioms-transferred" in axioms
    assert "--audit-manifest" in lint and "--audit-manifest" in axioms
    assert all(
        step.get("with", {}).get("name") != "formal-audit"
        for step in jobs["proof-axioms"]["steps"]
    )
    assert any(
        step.get("with", {}).get("name") == "formal-audit"
        for step in jobs["audited-proof"]["steps"]
    )
