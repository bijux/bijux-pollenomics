"""Bind private laboratory output to its source owners and inputs."""

from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.cereal_laboratory import (
    inventory,
    publication,
)


class Evidence:
    def input_records(self) -> list[dict[str, str]]:
        return [{"path": "native", "sha256": "source"}]

    def manifest(self) -> dict[str, str]:
        return {"source_snapshot_id": "snapshot"}

    def assert_unchanged(self) -> None:
        pass


def test_same_directory_owner_and_swapped_lookup_callable_refuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(__file__).resolve().parents[6]
    publication._validate_source_owners(root)
    with monkeypatch.context() as altered:
        altered.setattr(
            inventory,
            "__file__",
            str(Path(str(inventory.__file__)).with_name("other.py")),
        )
        with pytest.raises(ValueError, match="source owner"):
            publication._validate_source_owners(root)
    monkeypatch.setattr(inventory, "classify_occurrences", lambda *_: [])
    with pytest.raises(ValueError, match="lookup callable"):
        publication._validate_source_owners(root)


def test_source_and_authority_rechecked_before_private_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    register, screen, lookup, policy = (
        tmp_path / name for name in ("register", "screen", "lookup", "policy")
    )
    for path in (register, screen, lookup, policy):
        path.write_bytes(path.name.encode())
    counts: dict[str, Any] = {
        "source_inputs": [{"path": "native", "sha256": "source"}],
        "source_snapshot_id": "snapshot",
        "register_sha256": sha256(b"register").hexdigest(),
        "retained_screen_sha256": sha256(b"screen").hexdigest(),
        "source_use": {
            "authority_input_sha256": {str(policy): sha256(b"policy").hexdigest()}
        },
    }
    monkeypatch.setattr(publication, "read_neotoma_evidence", lambda *_: Evidence())
    publication._source_unchanged(
        counts, tmp_path, tmp_path, register, screen, lookup, b"lookup"
    )
    policy.write_bytes(b"changed")
    with pytest.raises(ValueError, match="authority changed"):
        publication._source_unchanged(
            counts, tmp_path, tmp_path, register, screen, lookup, b"lookup"
        )
    policy.unlink()
    policy.symlink_to(register)
    with pytest.raises(ValueError, match="authority changed"):
        publication._source_unchanged(
            counts, tmp_path, tmp_path, register, screen, lookup, b"lookup"
        )


def test_empty_tables_and_synthetic_control_retain_explicit_states() -> None:
    assert (
        publication._table([], ("sample_id", "dataset_id")) == b"dataset_id,sample_id\n"
    )
    control = publication._synthetic_control()
    assert control["assessment"] == "measurement_break_warning"
    assert control["separate_rye"] == [None, 1]
    assert control["scope"].startswith("synthetic_control_")
