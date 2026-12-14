"""Fail-closed controls for receipt-bound Lean runtime reconstruction."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.formal import audit_bundle, gate


@pytest.fixture
def bundle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, Path, Path, dict[str, object]]:
    formal = tmp_path / "formal"
    formal.mkdir()
    build = tmp_path / "build"
    (build / ".lake/build/lib/lean").mkdir(parents=True)
    source = tmp_path / "runtime"
    source.write_bytes(b"verified lean runtime")
    identity: dict[str, object] = {
        "shared_runtime": {
            "path": str(source),
            "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        }
    }
    (build / ".formal-gate-build.json").write_text(json.dumps({"toolchain": identity}))
    monkeypatch.setattr(gate, "toolchain_identity", lambda _: identity)
    return formal, build, source, identity


def test_full_transfer_requires_full_receipt_validation(
    bundle: tuple[Path, Path, Path, dict[str, object]], monkeypatch: pytest.MonkeyPatch
) -> None:
    formal, build, source, _ = bundle
    observed: list[tuple[Path, Path]] = []
    monkeypatch.setattr(
        gate, "validate_build_receipt", lambda f, b: observed.append((f, b))
    )
    gate.restore_transferred_runtime(formal, build)
    assert observed == [(formal, build)]
    assert (
        build / ".lake/build/lib/lean" / gate._shared_runtime_name()
    ).read_bytes() == source.read_bytes()
    with pytest.raises(ValueError, match="must omit"):
        gate.restore_transferred_runtime(formal, build)


def test_changed_toolchain_or_malformed_receipt_is_refused(
    bundle: tuple[Path, Path, Path, dict[str, object]],
) -> None:
    formal, build, _, _ = bundle
    receipt = build / ".formal-gate-build.json"
    receipt.write_text(json.dumps({"toolchain": {}}))
    with pytest.raises(ValueError, match="toolchain differs"):
        gate.restore_transferred_runtime(formal, build)
    receipt.write_text("not json")
    with pytest.raises(ValueError, match="receipt is missing or invalid"):
        gate.restore_transferred_runtime(formal, build)


def test_runtime_changed_after_identification_is_refused(
    bundle: tuple[Path, Path, Path, dict[str, object]],
) -> None:
    formal, build, source, _ = bundle
    source.write_bytes(b"modified")
    with pytest.raises(ValueError, match="runtime changed"):
        gate.restore_transferred_runtime(formal, build)


def test_invalid_build_receipt_fails_after_restore(
    bundle: tuple[Path, Path, Path, dict[str, object]], monkeypatch: pytest.MonkeyPatch
) -> None:
    formal, build, _, _ = bundle

    def reject(*_args: object) -> None:
        raise ValueError("build differs")

    monkeypatch.setattr(gate, "validate_build_receipt", reject)
    with pytest.raises(ValueError, match="build differs"):
        gate.restore_transferred_runtime(formal, build)


def test_linked_runtime_or_receipt_is_refused(
    bundle: tuple[Path, Path, Path, dict[str, object]], tmp_path: Path
) -> None:
    formal, build, _, _ = bundle
    runtime = build / ".lake/build/lib/lean" / gate._shared_runtime_name()
    target = tmp_path / "target"
    target.write_bytes(b"unchanged")
    runtime.symlink_to(target)
    with pytest.raises(ValueError):
        gate.restore_transferred_runtime(formal, build)
    assert target.read_bytes() == b"unchanged"
    runtime.unlink()
    receipt = build / ".formal-gate-build.json"
    receipt.unlink()
    receipt.symlink_to(target)
    with pytest.raises(ValueError, match="receipt cannot be linked"):
        gate.restore_transferred_runtime(formal, build)


def test_audit_subset_is_validated_with_same_run_identity(
    bundle: tuple[Path, Path, Path, dict[str, object]],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    formal, build, _, _ = bundle
    manifest = tmp_path / "manifest.json"
    manifest.write_bytes(b"manifest")
    observed: list[tuple[Path, Path, bytes, str, str]] = []
    monkeypatch.setattr(audit_bundle, "_run_identity", lambda: ("head", "run"))
    monkeypatch.setattr(
        audit_bundle,
        "validate_subset",
        lambda f, b, data, *, head, run: observed.append((f, b, data, head, run)),
    )
    gate.restore_transferred_runtime(formal, build, manifest)
    assert observed == [(formal, build, b"manifest", "head", "run")]


def test_audit_manifest_mutation_is_refused(
    bundle: tuple[Path, Path, Path, dict[str, object]],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    formal, build, _, _ = bundle
    manifest = tmp_path / "manifest.json"
    manifest.write_bytes(b"manifest")
    monkeypatch.setattr(audit_bundle, "_run_identity", lambda: ("head", "run"))
    monkeypatch.setattr(
        audit_bundle,
        "validate_subset",
        lambda *_args, **_kw: manifest.write_bytes(b"changed"),
    )
    with pytest.raises(ValueError, match="manifest changed"):
        gate.restore_transferred_runtime(formal, build, manifest)


def test_cli_accepts_manifest_for_runtime_restore(
    bundle: tuple[Path, Path, Path, dict[str, object]],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import sys

    _, build, _, _ = bundle
    manifest = tmp_path / "manifest.json"
    seen: list[tuple[Path, Path, Path | None]] = []
    monkeypatch.setattr(gate, "_owned_root", lambda path: path)
    monkeypatch.setattr(
        gate, "restore_transferred_runtime", lambda f, b, m: seen.append((f, b, m))
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "gate",
            "restore-transferred-runtime",
            "--build-root",
            str(build),
            "--audit-manifest",
            str(manifest),
        ],
    )
    gate.main()
    assert seen == [(gate.ROOT / "formal", build, manifest)]
