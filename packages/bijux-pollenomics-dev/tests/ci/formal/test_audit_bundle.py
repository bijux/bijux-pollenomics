"""Bind a transferred audit subset to the rechecked full build."""

from __future__ import annotations

import json
from pathlib import Path
import shutil

import pytest

from bijux_pollenomics_dev.ci.formal import audit_bundle, gate

HEAD = "a" * 40
RUN = "12345"


def fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, bytes]:
    formal = gate.ROOT / "formal"
    full = tmp_path / "full"
    shutil.copytree(formal, full, ignore=shutil.ignore_patterns(".lake"))
    library = full / ".lake/build/lib/lean/Pollenomics"
    library.mkdir(parents=True)
    (library / "example.olean").write_bytes(b"proof object")
    (library.parent / gate._shared_runtime_name()).write_bytes(b"shared runtime")
    binaries = full / ".lake/build/bin"
    binaries.mkdir(parents=True)
    (binaries / "pairing-checker").write_bytes(b"pairing checker")
    (binaries / "other-checker").write_bytes(b"other checker")
    monkeypatch.setattr(
        gate, "toolchain_identity", lambda _build: {"version": "fixture"}
    )
    gate.record_build_receipt(formal, full)
    manifest = audit_bundle.create_manifest(formal, full, head=HEAD, run=RUN)
    subset = tmp_path / "subset"
    shutil.copytree(formal, subset, ignore=shutil.ignore_patterns(".lake"))
    shutil.copytree(full / ".lake/build/lib/lean", subset / ".lake/build/lib/lean")
    (subset / ".lake/build/bin").mkdir(parents=True)
    shutil.copyfile(
        binaries / "pairing-checker", subset / ".lake/build/bin/pairing-checker"
    )
    shutil.copyfile(
        full / ".formal-gate-build.json", subset / ".formal-gate-build.json"
    )
    return subset, manifest


def test_transferred_subset_matches_the_verified_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    subset, manifest = fixture(tmp_path, monkeypatch)
    audit_bundle.validate_subset(
        gate.ROOT / "formal", subset, manifest, head=HEAD, run=RUN
    )


def test_manifest_requires_the_complete_unchanged_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture(tmp_path, monkeypatch)
    full = tmp_path / "full"
    (full / ".lake/build/bin/other-checker").write_bytes(b"changed")
    with pytest.raises(ValueError):
        audit_bundle.create_manifest(gate.ROOT / "formal", full, head=HEAD, run=RUN)


@pytest.mark.parametrize(
    "change",
    (
        "object",
        "runtime",
        "checker",
        "source",
        "receipt",
        "extra",
        "head",
        "run",
        "duplicate",
        "toolchain",
        "missing",
        "linked",
    ),
)
def test_transferred_subset_refuses_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    subset, manifest = fixture(tmp_path, monkeypatch)
    head, run = HEAD, RUN
    if change == "object":
        (subset / ".lake/build/lib/lean/Pollenomics/example.olean").write_bytes(
            b"changed"
        )
    elif change == "runtime":
        (subset / ".lake/build/lib/lean" / gate._shared_runtime_name()).write_bytes(
            b"changed"
        )
    elif change == "checker":
        (subset / ".lake/build/bin/pairing-checker").write_bytes(b"changed")
    elif change == "source":
        (subset / "Pollenomics.lean").write_text("changed\n")
    elif change == "receipt":
        receipt = subset / ".formal-gate-build.json"
        receipt.write_bytes(receipt.read_bytes() + b" ")
    elif change == "extra":
        (subset / ".lake/build/bin/other-checker").write_bytes(b"extra")
    elif change == "head":
        head = "b" * 40
    elif change == "run":
        run = "999"
    elif change == "duplicate":
        payload = json.loads(manifest)
        manifest = manifest[:-1] + b',"run":"' + payload["run"].encode() + b'"}'
    elif change == "toolchain":
        monkeypatch.setattr(
            gate, "toolchain_identity", lambda _build: {"version": "other"}
        )
    elif change == "missing":
        (subset / ".lake/build/bin/pairing-checker").unlink()
    elif change == "linked":
        checker = subset / ".lake/build/bin/pairing-checker"
        checker.unlink()
        checker.symlink_to(tmp_path / "full/.lake/build/bin/pairing-checker")
    with pytest.raises(ValueError):
        audit_bundle.validate_subset(
            gate.ROOT / "formal", subset, manifest, head=head, run=run
        )
