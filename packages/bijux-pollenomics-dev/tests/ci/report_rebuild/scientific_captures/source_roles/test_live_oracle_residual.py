"""Bind prospective oracle residual reporting without changing captured runs."""

from __future__ import annotations

import hashlib
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.ownership import ReportOwnershipError
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles import (
    live_oracle_residual as subject,
)


def test_actual_runner_exactly_reconstructs_captured_bytes() -> None:
    root = next(
        p for p in Path(__file__).parents if (p / "configs/pytest.ini").is_file()
    )
    historical = subprocess.check_output(
        ["git", "show", "794cb962ada617915cc633cb53176cae9a5d90fe:" + subject.RUNNER],
        cwd=root,
    )
    current = (root / subject.RUNNER).read_bytes()
    assert subject.runner_residual_matches(historical, current)
    for changed in (
        current + b"# appended\n",
        current.replace(b'"finite_pairs"', b'"finite_pairS"', 1),
        current.replace(
            b'        case_result["status"] = "passed"',
            b'        case_result["status"] = "failed"',
            1,
        ),
    ):
        assert not subject.runner_residual_matches(historical, changed)
    assert not subject.runner_residual_matches(historical + b"\n", current)


def test_receipt_discloses_changed_reporting_and_no_historical_execution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = b"old\nprevious\nend\n"
    new = b"old\nreplacement\nend\n"
    root = tmp_path.resolve()
    target = root / subject.RUNNER
    target.parent.mkdir(parents=True)
    target.write_bytes(new)
    logical = "source/" + subject.RUNNER
    identity = {"bytes": len(old), "sha256": hashlib.sha256(old).hexdigest()}
    descriptor = SimpleNamespace(
        capture={"sha256": subject.CAPTURE_SHA256},
        members={logical: identity},
        groups=[{"resolved_paths": [(logical, subject.RUNNER)]}],
    )
    capsule: Any = SimpleNamespace(
        repository=root,
        prefix=subject.CAPTURE_PREFIX,
        descriptor=descriptor,
        detached=frozenset({logical}),
        read_source=lambda _: old,
        fresh=lambda: None,
    )
    monkeypatch.setattr(subject, "ORIGINAL", (len(old), identity["sha256"]))
    monkeypatch.setattr(
        subject, "POSTIMAGE", (len(new), hashlib.sha256(new).hexdigest())
    )
    monkeypatch.setattr(subject, "OLD_BLOCK", b"previous\n")
    monkeypatch.setattr(subject, "NEW_BLOCK", b"replacement\n")
    role = subject.validated_live_oracle_residual_source(
        root, {"path": subject.RUNNER, **identity}, logical, capsule
    )
    assert role["current_zero_finite_pair_reporting_changed"] is True
    assert role["current_unrepresentable_finite_residual_refused"] is True
    assert role["historical_execution_performed_by_reconstruction"] is False
    assert role["historical_outputs_regenerated"] is False
    target.write_bytes(new + b"# extra\n")
    with pytest.raises(ReportRebuildError):
        subject.validated_live_oracle_residual_source(
            root, {"path": subject.RUNNER, **identity}, logical, capsule
        )


@pytest.mark.parametrize(
    "damage",
    [
        "capture",
        "logical",
        "detached",
        "member",
        "mapping",
        "old_body",
        "current_body",
        "hardlink",
        "symlink",
    ],
)
def test_runner_capture_refuses_substitution_or_aliases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, damage: str
) -> None:
    old = b"old\nprevious\nend\n"
    new = b"old\nreplacement\nend\n"
    root = tmp_path.resolve()
    target = root / subject.RUNNER
    target.parent.mkdir(parents=True)
    target.write_bytes(new)
    logical = "source/" + subject.RUNNER
    identity = {"bytes": len(old), "sha256": hashlib.sha256(old).hexdigest()}
    descriptor = SimpleNamespace(
        capture={"sha256": subject.CAPTURE_SHA256},
        members={logical: dict(identity)},
        groups=[{"resolved_paths": [(logical, subject.RUNNER)]}],
    )
    capsule: Any = SimpleNamespace(
        repository=root,
        prefix=subject.CAPTURE_PREFIX,
        descriptor=descriptor,
        detached=frozenset({logical}),
        read_source=lambda _: old,
        fresh=lambda: None,
    )
    monkeypatch.setattr(subject, "ORIGINAL", (len(old), identity["sha256"]))
    monkeypatch.setattr(
        subject, "POSTIMAGE", (len(new), hashlib.sha256(new).hexdigest())
    )
    monkeypatch.setattr(subject, "OLD_BLOCK", b"previous\n")
    monkeypatch.setattr(subject, "NEW_BLOCK", b"replacement\n")
    if damage == "capture":
        descriptor.capture["sha256"] = "0" * 64
    elif damage == "logical":
        logical += "/foreign"
    elif damage == "detached":
        capsule.detached = frozenset()
    elif damage == "member":
        descriptor.members[logical]["sha256"] = "0" * 64
    elif damage == "mapping":
        descriptor.groups.append(descriptor.groups[0])
    elif damage == "old_body":
        capsule.read_source = lambda _: old + b"x"
    elif damage == "current_body":
        target.write_bytes(new + b"x")
    elif damage == "hardlink":
        (root / "other").hardlink_to(target)
    elif damage == "symlink":
        target.unlink()
        (root / "other").write_bytes(new)
        target.symlink_to(root / "other")
    with pytest.raises((ReportRebuildError, ReportOwnershipError, OSError)):
        subject.validated_live_oracle_residual_source(
            root, {"path": subject.RUNNER, **identity}, logical, capsule
        )
