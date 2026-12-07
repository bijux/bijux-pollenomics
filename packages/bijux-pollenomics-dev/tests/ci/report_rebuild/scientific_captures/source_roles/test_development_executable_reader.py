"""Bind the executable-read correction to the one original optimizer capture."""

import hashlib
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    validated_current_scientific_source,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles import (
    development_executable_reader as subject,
)

ROOT = Path(__file__).resolve().parents[7]


@pytest.mark.parametrize("name", sorted(subject.SOURCES))
def test_complete_old_module_is_reconstructed(name: str) -> None:
    old = subprocess.check_output(
        ["git", "show", "39b052c4fc54c69aeb7b140378ca11a15488a544:" + name], cwd=ROOT
    )
    current = (ROOT / name).read_bytes()
    assert subject.executable_reader_matches(name, old, current)
    assert not subject.executable_reader_matches(name, old + b"\n", current)
    assert not subject.executable_reader_matches(name, old, current + b"\n")
    altered = bytearray(current)
    altered[len(altered) // 2] ^= 1
    assert not subject.executable_reader_matches(name, old, bytes(altered))


@pytest.mark.parametrize("name", sorted(subject.SOURCES))
def test_dispatch_requires_exact_capture_binding(tmp_path: Path, name: str) -> None:
    root = tmp_path.resolve()
    old = subprocess.check_output(
        ["git", "show", "39b052c4fc54c69aeb7b140378ca11a15488a544:" + name], cwd=ROOT
    )
    current = (ROOT / name).read_bytes()
    path = root / name
    path.parent.mkdir(parents=True)
    path.write_bytes(current)
    member = {"bytes": len(old), "sha256": hashlib.sha256(old).hexdigest()}
    logical = "executions/optimizer-diagnostics/first-party-inputs/" + name
    descriptor = SimpleNamespace(
        capture={"sha256": subject.CAPTURE_SHA256},
        members={logical: member},
        groups=[{"resolved_paths": [(logical, name)]}],
    )
    capsule: Any = SimpleNamespace(
        repository=root,
        prefix=subject.CAPTURE,
        detached=frozenset({logical}),
        descriptor=descriptor,
        read_source=lambda _: old,
        fresh=lambda: None,
    )
    historical: Any = {"path": name, **member}
    result = validated_current_scientific_source(root, historical, logical, capsule)
    assert result is not None
    assert result["whole_old_module_reconstructed"] is True
    assert result["historical_native_execution_claimed"] is False
    descriptor.capture["sha256"] = "0" * 64
    with pytest.raises(ReportRebuildError, match="capture binding differs"):
        validated_current_scientific_source(root, historical, logical, capsule)
    descriptor.capture["sha256"] = subject.CAPTURE_SHA256
    descriptor.members[logical] = {"bytes": len(old), "sha256": "0" * 64}
    with pytest.raises(ReportRebuildError, match="capture binding differs"):
        validated_current_scientific_source(root, historical, logical, capsule)
    descriptor.members[logical] = member
    capsule.detached = frozenset()
    with pytest.raises(ReportRebuildError, match="capture binding differs"):
        validated_current_scientific_source(root, historical, logical, capsule)
    capsule.detached = frozenset({logical})
    capsule.repository = root / "other"
    with pytest.raises(ReportRebuildError, match="capture binding differs"):
        validated_current_scientific_source(root, historical, logical, capsule)
    capsule.repository = root
    with pytest.raises(ReportRebuildError, match="capture binding differs"):
        validated_current_scientific_source(root, historical, "wrong/" + name, capsule)
    descriptor.groups[0]["resolved_paths"] = [(logical, "other.py")]
    with pytest.raises(ReportRebuildError, match="capture binding differs"):
        validated_current_scientific_source(root, historical, logical, capsule)
    descriptor.groups[0]["resolved_paths"] = [(logical, name)]
    path.write_bytes(current + b"\n")
    with pytest.raises(ReportRebuildError):
        validated_current_scientific_source(root, historical, logical, capsule)
    path.write_bytes(old)
    descriptor.capture["sha256"] = "0" * 64
    assert (
        validated_current_scientific_source(root, historical, logical, capsule) is None
    )


@pytest.mark.parametrize("name", sorted(subject.SOURCES))
def test_unrelated_historical_identity_stays_current_strict(
    tmp_path: Path, name: str
) -> None:
    root = tmp_path.resolve()
    path = root / name
    path.parent.mkdir(parents=True)
    path.write_bytes(b"another historical source\n")
    historical: Any = {
        "path": name,
        "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    capsule: Any = SimpleNamespace(
        read_source=lambda _: b"another historical source\n",
        detached=frozenset(),
    )
    assert (
        validated_current_scientific_source(root, historical, "unrelated", capsule)
        is None
    )
    path.write_bytes(b"changed source\n")
    with pytest.raises(ReportRebuildError, match="Scientific source differs"):
        validated_current_scientific_source(root, historical, "unrelated", capsule)


@pytest.mark.parametrize("mutation", ["grow", "replace"])
def test_dispatch_refuses_current_source_mutation_during_bounded_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    name = sorted(subject.SOURCES)[0]
    root = tmp_path.resolve()
    old = subprocess.check_output(
        ["git", "show", "39b052c4fc54c69aeb7b140378ca11a15488a544:" + name], cwd=ROOT
    )
    current = (ROOT / name).read_bytes()
    path = root / name
    path.parent.mkdir(parents=True)
    path.write_bytes(current)
    member = {"bytes": len(old), "sha256": hashlib.sha256(old).hexdigest()}
    logical = "executions/optimizer-diagnostics/first-party-inputs/" + name
    capsule: Any = SimpleNamespace(
        repository=root,
        prefix=subject.CAPTURE,
        detached=frozenset({logical}),
        descriptor=SimpleNamespace(
            capture={"sha256": subject.CAPTURE_SHA256},
            members={logical: member},
            groups=[{"resolved_paths": [(logical, name)]}],
        ),
        read_source=lambda _: old,
        fresh=lambda: None,
    )
    original = os.read
    requests: list[int] = []

    def changing_read(fd: int, size: int) -> bytes:
        block = original(fd, size)
        requests.append(size)
        if len(requests) == 1:
            if mutation == "grow":
                with path.open("ab") as stream:
                    stream.write(b"x" * 32)
            else:
                replacement = path.with_suffix(".replacement")
                replacement.write_bytes(current)
                replacement.replace(path)
        return block

    monkeypatch.setattr(os, "read", changing_read)
    with pytest.raises(ReportRebuildError):
        validated_current_scientific_source(
            root, {"path": name, **member}, logical, capsule
        )
    assert sum(requests) <= max(len(old), len(current)) + 2
