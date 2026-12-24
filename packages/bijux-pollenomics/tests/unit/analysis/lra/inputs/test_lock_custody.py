"""Retained evidence and a newly declared lock have distinct identities."""

from __future__ import annotations

from copy import deepcopy
import hashlib
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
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
