"""Exercise bounded dependency receipts against the actual issue/verify path."""

from __future__ import annotations

import hashlib
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest

from bijux_pollenomics_dev.ci.formal import bokesjon_certificate as subject
from bijux_pollenomics_dev.ci.formal import gate, registry
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    point_membership,
    sample_contributions,
)


def test_issued_receipt_refuses_stale_inputs_and_ignores_unrelated_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, build = tmp_path / "repo", tmp_path / "build"

    def put(root: Path, path: Path | str, data: bytes = b"initial") -> Path:
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target

    put(repo, subject.SOURCE)
    put(repo, subject.PROTOCOL)
    for name in ("sample_contributions.py", "point_membership.py", "taxa/native.py"):
        put(repo, subject.PILOT / name)
    dirs = (
        subject.PREFIX,
        *[
            subject.PREFIX / Path(*subject.PILOT.relative_to(subject.PREFIX).parts[:i])
            for i in range(1, len(subject.PILOT.relative_to(subject.PREFIX).parts))
        ],
    )
    for directory in dirs:
        put(repo, directory / "__init__.py")
    for name in ("lean-toolchain", "lakefile.toml", "lake-manifest.json"):
        put(repo, "formal/" + name)
        put(build, name)
    for name in ("bokesjon_certificate.py", "gate.py", "axioms.py"):
        put(repo, subject.PREFIX / "ci/formal" / name)
    for name in gate._REGISTRY_MODULES:
        put(repo, subject.PREFIX / "ci/formal/registry" / name)
    put(repo, subject.PREFIX / "ci/__init__.py")
    put(repo, subject.PREFIX / "ci/formal/__init__.py")
    put(repo, "formal/Tests/Time/AgeWindowAudit.lean")
    entry = subject.ENTRY
    imported = Path("Pollenomics/Time/AgeWindow.lean")
    for relative in (entry, imported):
        put(repo, Path("formal") / relative)
        put(build, relative)
        put(build, Path(".lake/build/lib/lean") / relative.with_suffix(".olean"))
    external = put(tmp_path, "Lean.olean")
    put(build, ".lake/build/bin/age-window-checker")
    put(build, ".formal-gate-audits.json")
    put(build, ".formal-gate-build.json")

    def getfile(module: object) -> str:
        if module is sample_contributions:
            return str(repo / subject.PILOT / "sample_contributions.py")
        if module is point_membership:
            return str(repo / subject.PILOT / "point_membership.py")
        for name, item in gate._REGISTRY_MODULES.items():
            if module is item:
                return str(repo / subject.PREFIX / "ci/formal/registry" / name)
        return str(repo / subject.PREFIX / "ci/formal/gate.py")

    monkeypatch.setattr(inspect, "getfile", getfile)
    monkeypatch.setattr(gate, "toolchain_identity", lambda _: {"trusted": "toolchain"})
    audits: list[Path] = []
    monkeypatch.setattr(
        gate, "validate_audit_receipt", lambda formal, _: audits.append(formal)
    )
    monkeypatch.setattr(
        sample_contributions,
        "read_contributions",
        lambda *_args, **_kw: {"checked": True},
    )

    def lean(args: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        relative = Path(args[-1])
        dep = build / ".lake/build/lib/lean" / imported.with_suffix(".olean")
        return subprocess.CompletedProcess(
            args, 0, f"{dep if relative == entry else external}\n", ""
        )

    monkeypatch.setattr(subprocess, "run", lean)
    loader = "DYLD_LIBRARY_PATH" if sys.platform == "darwin" else "LD_LIBRARY_PATH"
    monkeypatch.setenv(loader, str(build / ".lake/build/lib/lean"))
    monkeypatch.setenv("LD_PRELOAD", "/untrusted/runtime")
    with pytest.raises(ValueError, match="loader environment"):
        subject.issue(repo, build)
    monkeypatch.delenv("LD_PRELOAD")
    receipt = subject.issue(repo, build)
    assert len(audits) == 2
    raw = json.dumps(receipt, sort_keys=True).encode()
    digest = hashlib.sha256(raw).hexdigest()
    subject.verify(repo, build, raw, digest)
    with monkeypatch.context() as foreign:
        foreign.setattr(
            inspect,
            "getfile",
            lambda module: (
                str(tmp_path / "foreign/registry.py")
                if module is registry
                else getfile(module)
            ),
        )
        with pytest.raises(ValueError, match="registry.*another checkout"):
            subject.verify(repo, build, raw, digest)
    extra = put(repo, subject.PREFIX / "ci/formal/registry/unexpected.py")
    with pytest.raises(ValueError, match="registry source inventory"):
        subject.verify(repo, build, raw, digest)
    extra.unlink()
    put(repo, "unrelated.txt", b"not a dependency")
    subject.verify(repo, build, raw, digest)
    for path in (
        repo / subject.SOURCE,
        repo / subject.PROTOCOL,
        repo / "formal/lakefile.toml",
        *(
            repo / subject.PREFIX / "ci/formal/registry" / name
            for name in gate._REGISTRY_MODULES
        ),
        repo / "formal" / imported,
        build / ".lake/build/bin/age-window-checker",
        build / ".formal-gate-build.json",
        repo / subject.PILOT / "point_membership.py",
    ):
        original = path.read_bytes()
        path.write_bytes(original + b"changed")
        with pytest.raises(ValueError):
            subject.verify(repo, build, raw, digest)
        path.write_bytes(original)
    with pytest.raises(ValueError, match="identity"):
        subject.verify(repo, build, raw + b" ", digest)
    (repo / subject.PROTOCOL).unlink()
    with pytest.raises(ValueError, match="missing"):
        subject.verify(repo, build, raw, digest)


def test_actual_bokesjon_certificate_with_audited_checker() -> None:
    """Exercise the native source consumer and same-job audited checker."""
    selected = os.environ.get("BIJUX_LRA_AGE_CHECKER")
    repository = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if selected is None or repository is None:
        pytest.skip("Same-job audited checker and Bokesjon source are required")
    checker = Path(selected).resolve()
    build = checker.parents[3]
    assert checker == build / ".lake/build/bin/age-window-checker"
    receipt = subject.issue(Path(repository), build)
    raw = json.dumps(receipt, sort_keys=True).encode()
    subject.verify(Path(repository), build, raw, hashlib.sha256(raw).hexdigest())
    assert receipt["dependencies"]["proof_closure"]
