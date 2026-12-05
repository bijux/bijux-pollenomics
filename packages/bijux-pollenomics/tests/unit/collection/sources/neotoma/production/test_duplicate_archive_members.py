"""Archive input must not silently choose among duplicate JSON members."""

import hashlib
import json
import math
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.neotoma.production import (
    load_validated_neotoma_raw_archive,
)
from bijux_pollenomics.collection.sources.neotoma.production.validation import (
    json_object,
)
from tests.unit.collection.sources.neotoma.test_neotoma_production import _raw_archive


def test_unique_archive_still_loads(tmp_path: Path) -> None:
    root = tmp_path / "raw"
    _raw_archive(root)
    result, identity = load_validated_neotoma_raw_archive(root)
    assert len(result) == 9
    assert identity


def test_unrelated_nonfinite_value_keeps_archive_decoder_behavior(
    tmp_path: Path,
) -> None:
    parsed = json_object(b'{"unrelated": NaN}', tmp_path / "part.json")
    value = parsed["unrelated"]
    assert isinstance(value, float) and math.isnan(value)


def test_part_refuses_duplicate_nested_age_with_matching_manifest_hash(
    tmp_path: Path,
) -> None:
    root = tmp_path / "raw"
    _raw_archive(root)
    part = root / "part-001.json"
    payload = json.loads(part.read_bytes())
    payload["rows"][0]["site"]["collectionunit"]["dataset"]["samples"] = [
        {"ages": [{"chronologyid": "TOKEN"}]}
    ]
    content = (
        json.dumps(payload)
        .replace('"chronologyid": "TOKEN"', '"chronologyid": 7, "chronologyid": 8')
        .encode()
    )
    part.write_bytes(content)
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["parts"][0]["sha256"] = hashlib.sha256(content).hexdigest()
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="duplicate member"):
        load_validated_neotoma_raw_archive(root)


def test_manifest_refuses_duplicate_members(tmp_path: Path) -> None:
    root = tmp_path / "raw"
    _raw_archive(root)
    path = root / "manifest.json"
    content = path.read_text()
    assert '"part_count": 9' in content
    path.write_text(
        content.replace('"part_count": 9', '"part_count": 8, "part_count": 9', 1)
    )
    with pytest.raises(ValueError, match="duplicate member"):
        load_validated_neotoma_raw_archive(root)
