"""Check restoration without replacing or accepting a different receipt."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location(
    "abb_membership_recovery", HERE / "recover_membership.py"
)
assert SPEC is not None and SPEC.loader is not None
recovery = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(recovery)


def _root(tmp_path: Path, data: bytes, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(recovery, "MEMBERSHIP_SHA256", hashlib.sha256(data).hexdigest())
    root = tmp_path / "checkout"
    for request in recovery.REQUESTS:
        target = root / request
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(
                {
                    "evidence": [
                        {
                            "evidence_id": "membership",
                            "path": recovery.MEMBERSHIP.as_posix(),
                            "sha256": hashlib.sha256(data).hexdigest(),
                        }
                    ]
                }
            )
        )
    return root


def test_recovery_checks_bytes_and_preserves_existing_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = b"source receipt\n"
    root = _root(tmp_path, data, monkeypatch)
    source = tmp_path / "retained.json"
    source.write_bytes(data)
    destination = recovery.recover(root, source)
    assert destination.read_bytes() == data
    assert recovery.recover(root, source) == destination
    destination.write_bytes(b"different")
    with pytest.raises(FileExistsError, match="different"):
        recovery.recover(root, source)
    assert destination.read_bytes() == b"different"


def test_recovery_refuses_wrong_bytes_and_disagreeing_requests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _root(tmp_path, b"expected", monkeypatch)
    source = tmp_path / "retained.json"
    source.write_bytes(b"changed")
    with pytest.raises(ValueError, match="does not match"):
        recovery.recover(root, source)
    assert not (root / recovery.MEMBERSHIP).exists()
    source.write_bytes(b"expected")
    request = root / recovery.REQUESTS[1]
    payload = json.loads(request.read_text())
    payload["evidence"][0]["sha256"] = "0" * 64
    request.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="disagree"):
        recovery.recover(root, source)
    assert not (root / recovery.MEMBERSHIP).exists()


def test_jointly_changed_requests_cannot_authorize_other_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _root(tmp_path, b"expected", monkeypatch)
    replacement = b"different"
    source = tmp_path / "retained.json"
    source.write_bytes(replacement)
    for name in recovery.REQUESTS:
        path = root / name
        payload = json.loads(path.read_text())
        payload["evidence"][0]["sha256"] = hashlib.sha256(replacement).hexdigest()
        path.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="identity differs"):
        recovery.recover(root, source)
    assert not (root / recovery.MEMBERSHIP).exists()
