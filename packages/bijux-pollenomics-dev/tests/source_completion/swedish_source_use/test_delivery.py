"""Private source-use products cannot replace or escape existing artifacts."""

from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_source_use.delivery import (
    write_review_bundle,
)


def test_output_boundary_refuses_existing_and_external_destinations(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repository"
    artifacts = root / "artifacts"
    artifacts.mkdir(parents=True)
    existing = artifacts / "existing"
    existing.mkdir()
    common: dict[str, Any] = {
        "repository": root,
        "raw_root": root,
        "normalized_root": root,
        "register": root,
        "register_sha256": "a" * 64,
        "policy": root,
        "capture": root,
        "capture_sha256": "b" * 64,
        "responses": root,
        "source_report": root,
        "source_report_sha256": "c" * 64,
        "metadata_manifest": root,
        "metadata_manifest_sha256": "d" * 64,
        "metadata_dir": root,
        "command": "synthetic",
    }
    for output in (existing, tmp_path / "outside"):
        with pytest.raises(ValueError, match="absent output"):
            write_review_bundle(output=output, **common)
    assert not (tmp_path / "outside").exists()
    assert list(existing.iterdir()) == []


def _synthetic_delivery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, swap: bool
) -> tuple[Path, dict[str, Any]]:
    import hashlib
    import json
    import subprocess
    from types import SimpleNamespace

    from bijux_pollenomics_dev.source_completion.swedish_source_use import delivery

    root = tmp_path / "repository"
    parent = root / "artifacts" / "private"
    parent.mkdir(parents=True)
    capture = root / "capture.json"
    capture.write_text(json.dumps({"results": []}))
    policy = root / "policy.txt"
    policy.write_bytes(b"policy")
    matrix = SimpleNamespace(
        summary={"source_snapshot_id": "sha256:" + "a" * 64}, register_sha256="b" * 64
    )
    monkeypatch.setattr(delivery, "read_neotoma_evidence", lambda *_: object())
    monkeypatch.setattr(
        delivery, "materialize_public_observations", lambda *_, **__: ({}, {})
    )
    monkeypatch.setattr(delivery, "capture_use_matrix", lambda *_: matrix)
    monkeypatch.setattr(delivery, "reconcile_public_counts", lambda *_: matrix)
    monkeypatch.setattr(
        delivery, "prepare_requests", lambda *_: {"status": "drafts_not_sent"}
    )

    def products(*_args: Any) -> dict[str, bytes]:
        if swap:
            parent.rename(parent.with_name("moved"))
            parent.mkdir()
        return {
            "public-export-test.json": b"{}",
            "controlled-public/status.csv": b"withheld\n",
        }

    monkeypatch.setattr(delivery, "build_products", products)
    monkeypatch.setattr(
        subprocess, "run", lambda *_, **__: SimpleNamespace(stdout="head\n")
    )
    values: dict[str, Any] = {
        "repository": root,
        "output": parent / "result",
        "raw_root": root,
        "normalized_root": root,
        "register": root,
        "register_sha256": "a" * 64,
        "policy": policy,
        "capture": capture,
        "capture_sha256": hashlib.sha256(capture.read_bytes()).hexdigest(),
        "responses": root,
        "source_report": root,
        "source_report_sha256": "c" * 64,
        "metadata_manifest": root,
        "metadata_manifest_sha256": "d" * 64,
        "metadata_dir": root,
        "command": "synthetic",
    }
    return parent, values


def test_parent_replacement_during_preparation_refuses_private_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    parent, values = _synthetic_delivery(tmp_path, monkeypatch, swap=True)
    with pytest.raises(ValueError, match="parent changed"):
        write_review_bundle(**values)
    assert not (parent / "result").exists()
    assert not (parent.with_name("moved") / "result").exists()


def test_owned_private_bundle_has_restricted_file_modes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import stat

    parent, values = _synthetic_delivery(tmp_path, monkeypatch, swap=False)
    write_review_bundle(**values)
    root = parent / "result"
    assert stat.S_IMODE(root.stat().st_mode) == 0o700
    assert all(
        stat.S_IMODE(p.stat().st_mode) == 0o600 for p in root.rglob("*") if p.is_file()
    )
