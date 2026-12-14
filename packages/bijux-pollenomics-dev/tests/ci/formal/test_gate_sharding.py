"""Exercise complete and failed formal-audit shards against real gate control flow."""

from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.ci.formal import audit_shards as shards
from bijux_pollenomics_dev.ci.formal import gate


def test_source_lint_shards_cover_exactly_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in (
        "Pollenomics.lean",
        "Pollenomics/A.lean",
        "Pollenomics/B.lean",
        "Tests/Audit.lean",
    ):
        file = tmp_path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("-- fixture\n")
    monkeypatch.setattr(
        gate, "AUDITS", (gate.Audit("Tests/Audit.lean", "A.thm", "a.txt"),)
    )
    monkeypatch.setattr(gate, "validate_lean_style", lambda *args: None)
    monkeypatch.setattr(gate, "validate_proof_imports", lambda *args: None)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            [], 1, "unused variable", ""
        ),
    )
    calls = []
    monkeypatch.setattr(
        gate,
        "_run_lean_batch",
        lambda build, selected, flags, emit: calls.append(selected),
    )
    for shard in (0, 1):
        gate.run_lint(
            tmp_path, tmp_path, False, receipt_validator=lambda *args: None, shard=shard
        )
    assert not set(calls[0]) & set(calls[1])
    assert set(calls[0]) | set(calls[1]) == {
        "Pollenomics.lean",
        "Pollenomics/A.lean",
        "Pollenomics/B.lean",
    }
    with pytest.raises(ValueError):
        gate.run_lint(
            tmp_path, tmp_path, True, receipt_validator=lambda *args: None, shard=0
        )


def test_axiom_shard_failure_never_publishes_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registry = (
        gate.Audit("Tests/A.lean", "A.thm", "a.txt"),
        gate.Audit("Tests/B.lean", "B.thm", "b.txt"),
    )
    monkeypatch.setattr(gate, "AUDITS", registry)
    monkeypatch.setattr(gate, "validate_audits", lambda *args: None)
    from bijux_pollenomics_dev.ci.formal import audit_bundle

    monkeypatch.setattr(audit_bundle, "_run_identity", lambda: ("a" * 40, "123"))
    for name in (
        "Pollenomics/Data/Pairing.lean",
        "Tests/Data/PairingAudit.lean",
        ".lake/build/bin/pairing-checker",
        ".formal-gate-build.json",
    ):
        file = tmp_path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("fixture")
    selected = []
    monkeypatch.setattr(
        gate,
        "_run_lean_batch",
        lambda build, paths, flags, emit: selected.append(paths),
    )
    gate.run_audits(
        tmp_path,
        tmp_path,
        receipt_validator=lambda *args: None,
        candidate=True,
        shard=0,
    )
    assert selected == [("Tests/A.lean",)]
    keys = shards.axiom_keys(
        tuple((item.path, item.theorem, item.log) for item in registry)
    )
    assert (tmp_path / ".formal-gate-axioms.json").read_bytes() == shards.candidate(
        b"fixture", keys, 0, 2, kind="axioms", head="a" * 40, run="123"
    )

    def fail(*args: object, **kwargs: object) -> None:
        raise subprocess.CalledProcessError(1, ["lean"])

    monkeypatch.setattr(gate, "_run_lean_batch", fail)
    with pytest.raises(subprocess.CalledProcessError):
        gate.run_audits(
            tmp_path,
            tmp_path,
            receipt_validator=lambda *args: None,
            candidate=True,
            shard=0,
        )
    assert (tmp_path / ".formal-gate-axioms.json").read_text() == '{"status":"running"}'
    with pytest.raises(ValueError):
        gate.run_audits(
            tmp_path,
            tmp_path,
            receipt_validator=lambda *args: None,
            candidate=False,
            shard=0,
        )


def test_partial_axiom_stage_invalidates_existing_complete_receipt(
    tmp_path: Path,
) -> None:
    receipt = tmp_path / ".formal-gate-audits.json"
    receipt.write_text('{"status":"passed"}')
    with pytest.raises(ValueError, match="partial axiom audit"):
        gate.run_axiom_stage(tmp_path, candidate=False, shard=0)
    assert receipt.read_text() == '{"status":"running"}'
