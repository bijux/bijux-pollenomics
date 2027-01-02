"""Saved-run identity projections must not mutate reader-owned manifests."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.outputs.love_execution_contract import (
    validate_love_execution,
)
from bijux_pollenomics.analysis.lra.outputs.reveals_execution_contract import (
    validate_reveals_child,
)


def _digest(value: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode()
    ).hexdigest()


@pytest.mark.parametrize("contradictory", [False, True])
def test_reveals_child_projection_preserves_reader_owned_manifest(
    tmp_path: Path, contradictory: bool
) -> None:
    root = tmp_path / "regional"
    root.mkdir()
    child_path = root / "run_manifest.json"
    child_path.touch()
    identity: dict[str, Any] = {
        "algorithm": "REVEALS",
        "schema_version": "1.0.0",
        "parameters": {
            "basin_diameter_m": 300,
            "basin_type": "lake",
            "distance_weighting": "lsm unstable",
            "iterations": 2 if contradictory else 1,
        },
    }
    child = {**identity, "generated_at_utc": "2026-01-01T00:00:00Z"}
    parent = {"parameters": {"regional_child_manifest_sha256": _digest(identity)}}
    before = deepcopy((parent, child))
    request = {
        "operation": "lra",
        "regional": {"basin": {"diameter_m": 300, "site_type": "lake"}},
        "configuration": {"reveals": {"iterations": 1}},
    }

    def read_json(path: Path) -> dict[str, Any]:
        return child if path == child_path else parent

    if contradictory:
        with pytest.raises(ValueError, match="iterations differs"):
            validate_reveals_child(root, request, read_json)
    else:
        validate_reveals_child(root, request, read_json)
        validate_reveals_child(root, request, read_json)
    assert (parent, child) == before


@pytest.mark.parametrize("contradictory", [False, True])
def test_love_projection_preserves_reader_owned_manifest(
    tmp_path: Path, contradictory: bool
) -> None:
    root = tmp_path / "numerical"
    root.mkdir()
    outer_path = tmp_path / "scientific_manifest.json"
    outer_path.touch()
    identity: dict[str, Any] = {"algorithm": "LOVE", "parameters": {}}
    local = {**identity, "generated_at_utc": "2026-01-01T00:00:00Z"}
    outer = {"algorithm": "other" if contradictory else "LOVE", "parameters": {}}
    before = deepcopy((local, outer))

    def read_json(path: Path) -> dict[str, Any]:
        return outer if path == outer_path else local

    if contradictory:
        with pytest.raises(ValueError, match="differs from scientific manifest"):
            validate_love_execution(
                tmp_path, root, {}, {"operation": "love"}, {}, read_json
            )
    else:
        assert not validate_love_execution(
            tmp_path, root, {}, {"operation": "love"}, {}, read_json
        )
        assert not validate_love_execution(
            tmp_path, root, {}, {"operation": "love"}, {}, read_json
        )
    assert (local, outer) == before
