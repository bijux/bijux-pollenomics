"""The metadata roster never grants source-use rights."""

from copy import deepcopy
import hashlib
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_source_use import register


def rows() -> list[dict[str, Any]]:
    return [
        {"entity_kind": "site", "site_id": "site:1"},
        {
            "entity_kind": "collection_unit",
            "collection_unit_id": "unit:1",
            "site_id": "site:1",
        },
        {
            "entity_kind": "dataset",
            "dataset_id": "dataset:1",
            "collection_unit_id": "unit:1",
            "site_id": "site:1",
        },
        {
            "entity_kind": "dataset",
            "dataset_id": "dataset:2",
            "collection_unit_id": "unit:1",
            "site_id": "site:1",
        },
        *[
            {
                "entity_kind": "sample",
                "sample_id": f"sample:{i}",
                "dataset_id": f"dataset:{1 if i < 3 else 2}",
                "collection_unit_id": "unit:1",
                "site_id": "site:1",
            }
            for i in range(1, 4)
        ],
    ]


def test_every_source_class_and_use_remains_unassessed() -> None:
    result, summary = register.build_use_matrix(rows(), "sha256:" + "a" * 64)
    assert summary == {
        "sites": 1,
        "collection_units": 1,
        "datasets": 2,
        "samples": 3,
        "matrix_rows": 70,
        "granted_use_decisions": 0,
    }
    assert {(row["source_key"], row["registered_samples"]) for row in result} == {
        ("dataset:1", 2),
        ("dataset:2", 1),
    }
    assert all(
        row["permission_status"] == "not_assessed"
        and row["authorization"] == "not_granted"
        and row["evidence_revision"] is None
        for row in result
    )


@pytest.mark.parametrize(
    "mutation", ["duplicate", "missing_owner", "foreign_sample", "bad_kind"]
)
def test_invalid_roster_is_refused(mutation: str) -> None:
    value = deepcopy(rows())
    if mutation == "duplicate":
        value.append(deepcopy(value[-1]))
    elif mutation == "missing_owner":
        value[1]["site_id"] = "site:missing"
    elif mutation == "foreign_sample":
        value[-1]["collection_unit_id"] = "unit:foreign"
    else:
        value[0]["entity_kind"] = []
    with pytest.raises(ValueError):
        register.build_use_matrix(value, "sha256:" + "a" * 64)


def test_exact_register_capture_and_change_detection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "register.parquet"
    path.write_bytes(b"pinned register")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    metadata = {
        "schema_version": "swedish-source-register.v2",
        "source_snapshot": "sha256:" + "a" * 64,
        "owner_evidence_status": "unresolved",
        "query_sha256": "b" * 64,
    }
    table = SimpleNamespace(
        schema=SimpleNamespace(
            metadata={
                b"bijux.source_register": __import__("json").dumps(metadata).encode()
            }
        ),
        to_pylist=rows,
    )
    monkeypatch.setattr(register, "_read_register", lambda _raw: table)
    assert register.capture_use_matrix(path, digest).summary["samples"] == 3
    with pytest.raises(ValueError, match="declared identity"):
        register.capture_use_matrix(path, "0" * 64)

    def changed(_raw: bytes) -> Any:
        path.write_bytes(b"changed")
        return table

    monkeypatch.setattr(register, "_read_register", changed)
    with pytest.raises(ValueError, match="changed during"):
        register.capture_use_matrix(path, digest)
