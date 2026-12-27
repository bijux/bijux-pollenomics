"""Publication rechecks source identity before handing off private bytes."""

from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma import dating_control_capture
from bijux_pollenomics_dev.source_completion.neotoma import (
    dating_control_publication as publication,
)


class Evidence:
    def input_records(self) -> list[dict[str, str]]:
        return [{"path": "native", "sha256": "source"}]

    def manifest(self) -> dict[str, str]:
        return {"source_snapshot_id": "snapshot"}

    def assert_unchanged(self) -> None:
        pass


def test_same_directory_foreign_owner_and_replaced_callable_refuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(__file__).resolve().parents[5]
    publication._validate_source_owners(root)
    with monkeypatch.context() as altered:
        altered.setattr(
            dating_control_capture,
            "__file__",
            str(Path(str(dating_control_capture.__file__)).with_name("other.py")),
        )
        with pytest.raises(ValueError, match="source owner"):
            publication._validate_source_owners(root)
    monkeypatch.setattr(dating_control_capture, "build_occurrence_graph", lambda _: {})
    with pytest.raises(ValueError, match="graph callable"):
        publication._validate_source_owners(root)


def test_authority_and_source_inputs_rechecked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    register, screen, policy = (
        tmp_path / name for name in ("register", "screen", "policy")
    )
    register.write_bytes(b"register")
    screen.write_bytes(b"screen")
    policy.write_bytes(b"policy")
    capture: dict[str, Any] = {
        "source_input_records": [{"path": "native", "sha256": "source"}],
        "source_snapshot_id": "snapshot",
        "register_sha256": sha256(b"register").hexdigest(),
        "screen_sha256": sha256(b"screen").hexdigest(),
        "authority_inputs": {str(policy): sha256(b"policy").hexdigest()},
    }
    monkeypatch.setattr(publication, "read_neotoma_evidence", lambda *_: Evidence())
    publication._inputs_unchanged(capture, tmp_path, tmp_path, register, screen)
    policy.write_bytes(b"changed")
    with pytest.raises(ValueError, match="authority input changed"):
        publication._inputs_unchanged(capture, tmp_path, tmp_path, register, screen)
    policy.unlink()
    policy.symlink_to(register)
    with pytest.raises(ValueError, match="symbolic link"):
        publication._inputs_unchanged(capture, tmp_path, tmp_path, register, screen)


def test_source_epoch_mismatch_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    capture = {"source_input_records": [], "source_snapshot_id": "snapshot"}
    monkeypatch.setattr(publication, "read_neotoma_evidence", lambda *_: Evidence())
    with pytest.raises(ValueError, match="Native evidence changed"):
        publication._inputs_unchanged(capture, tmp_path, tmp_path, tmp_path, tmp_path)
