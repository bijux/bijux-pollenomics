"""Retained evidence and a newly declared lock have distinct identities."""

from __future__ import annotations

from copy import deepcopy
import hashlib
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.inputs import lock_custody
from bijux_pollenomics.analysis.lra.inputs.lock_custody import prepare_current_request
from bijux_pollenomics.analysis.lra.inputs.validation import validate_request

from ..support import request_fixture


def test_retained_and_current_locks_are_checked_separately(tmp_path: Path) -> None:
    historical = request_fixture(tmp_path)
    lock = next(
        row for row in historical["evidence"] if row["role"] == "dependency_lock"
    )
    archive = tmp_path / "historical.lock"
    archive.write_bytes((tmp_path / lock["path"]).read_bytes())
    lock["path"] = "uv.lock"
    (tmp_path / "uv.lock").write_bytes(b"a different current lock")
    original = deepcopy(historical)
    custody = prepare_current_request(
        historical, input_root=tmp_path, archived_lock=archive
    )
    assert historical == original
    assert (
        custody.historical_lock_sha256
        == hashlib.sha256(archive.read_bytes()).hexdigest()
    )
    assert (
        custody.current_lock_sha256
        == hashlib.sha256(b"a different current lock").hexdigest()
    )
    validate_request(custody.current_request(), input_root=tmp_path)
    (tmp_path / "uv.lock").write_bytes(b"changed after binding")
    with pytest.raises(LRARefusal, match="dependency_lock"):
        validate_request(custody.current_request(), input_root=tmp_path)
    (tmp_path / "uv.lock").write_bytes(b"a different current lock")
    with pytest.raises(LRARefusal, match="dependency_lock"):
        validate_request(historical, input_root=tmp_path)
    archive.write_bytes(b"tampered")
    with pytest.raises(LRARefusal, match="dependency_lock"):
        prepare_current_request(historical, input_root=tmp_path, archived_lock=archive)
    archive.unlink()
    with pytest.raises(LRARefusal, match="dependency_lock"):
        prepare_current_request(historical, input_root=tmp_path, archived_lock=archive)


def test_non_lock_source_mutation_and_duplicate_lock_are_refused(
    tmp_path: Path,
) -> None:
    historical = request_fixture(tmp_path)
    lock = next(
        row for row in historical["evidence"] if row["role"] == "dependency_lock"
    )
    archive = tmp_path / "historical.lock"
    archive.write_bytes((tmp_path / lock["path"]).read_bytes())
    lock["path"] = "uv.lock"
    (tmp_path / "uv.lock").write_bytes(b"current")
    (tmp_path / "raw_snapshot.txt").write_bytes(b"altered")
    with pytest.raises(LRARefusal, match="raw_snapshot"):
        prepare_current_request(historical, input_root=tmp_path, archived_lock=archive)
    historical["evidence"].append(deepcopy(lock))
    with pytest.raises(ValueError, match="exactly one"):
        prepare_current_request(historical, input_root=tmp_path, archived_lock=archive)


def test_archive_symlink_and_outside_root_are_refused(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    historical = request_fixture(root)
    lock = next(
        row for row in historical["evidence"] if row["role"] == "dependency_lock"
    )
    outside = tmp_path / "outside.lock"
    outside.write_bytes((root / lock["path"]).read_bytes())
    lock["path"] = "uv.lock"
    (root / "uv.lock").write_bytes(b"current")
    with pytest.raises(ValueError):
        prepare_current_request(historical, input_root=root, archived_lock=outside)
    link = root / "historical.lock"
    link.symlink_to(outside)
    with pytest.raises(ValueError):
        prepare_current_request(historical, input_root=root, archived_lock=link)
    link.unlink()
    inside = root / "inside.lock"
    inside.write_bytes(outside.read_bytes())
    link.symlink_to(inside)
    with pytest.raises(LRARefusal):
        prepare_current_request(historical, input_root=root, archived_lock=link)


def test_persistent_archive_mutation_during_validation_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    historical = request_fixture(tmp_path)
    lock = next(
        row for row in historical["evidence"] if row["role"] == "dependency_lock"
    )
    archive = tmp_path / "historical.lock"
    archive.write_bytes((tmp_path / lock["path"]).read_bytes())
    lock["path"] = "uv.lock"
    (tmp_path / "uv.lock").write_bytes(b"current")
    original = lock_custody.validate_request
    calls = 0

    def mutate_after_current(*args: object, **kwargs: object) -> object:
        nonlocal calls
        result = original(*args, **kwargs)
        calls += 1
        if calls == 2:
            archive.write_bytes(b"changed during validation")
        return result

    monkeypatch.setattr(lock_custody, "validate_request", mutate_after_current)
    with pytest.raises(LRARefusal, match="dependency_lock"):
        prepare_current_request(historical, input_root=tmp_path, archived_lock=archive)


def test_historical_validation_never_rebinds_current_execution(tmp_path: Path) -> None:
    historical = request_fixture(tmp_path)
    lock = next(
        row for row in historical["evidence"] if row["role"] == "dependency_lock"
    )
    archive = tmp_path / "retained.lock"
    archive.write_bytes((tmp_path / lock["path"]).read_bytes())
    lock["path"] = "uv.lock"
    original = deepcopy(historical)
    # Historical validation must not depend on a current lock at all.
    lock_custody.validate_historical_request(
        historical, input_root=tmp_path, archived_lock=archive
    )
    assert historical == original
    with pytest.raises(LRARefusal, match="dependency_lock"):
        validate_request(historical, input_root=tmp_path)
    archive.write_bytes(b"altered")
    with pytest.raises(LRARefusal, match="dependency_lock"):
        lock_custody.validate_historical_request(
            historical, input_root=tmp_path, archived_lock=archive
        )
    archive.unlink()
    with pytest.raises(LRARefusal, match="dependency_lock"):
        lock_custody.validate_historical_request(
            historical, input_root=tmp_path, archived_lock=archive
        )
