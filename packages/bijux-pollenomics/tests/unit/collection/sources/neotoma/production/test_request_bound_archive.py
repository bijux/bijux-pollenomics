"""Request-bound archives opt into bounded part counts without changing legacy rules."""

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.neotoma.production import (
    load_validated_neotoma_raw_archive,
)
from bijux_pollenomics.collection.sources.neotoma.production.execution_api import (
    _load_request_bound_raw_archive_unverified,
)
from tests.unit.collection.sources.neotoma.test_neotoma_production import _raw_archive


def make_one_part(root: Path) -> None:
    _raw_archive(root)
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    part_path = root / "part-001.json"
    payload = json.loads(part_path.read_bytes())
    payload["part_count"] = 1
    content = json.dumps(payload).encode()
    part_path.write_bytes(content)
    for path in root.glob("part-*.json"):
        if path != part_path:
            path.unlink()
    manifest["request_bound_archive"] = "neotoma-request-bound.v2"
    manifest["part_count"] = manifest["row_count"] = 1
    manifest["requested_dataset_ids"] = manifest["downloaded_dataset_ids"] = [1]
    manifest["requested_dataset_count"] = manifest["downloaded_dataset_count"] = 1
    manifest["parts"] = manifest["parts"][:1]
    manifest["parts"][0]["sha256"] = hashlib.sha256(content).hexdigest()
    manifest_path.write_text(json.dumps(manifest))


def test_variable_part_count_is_explicit_and_legacy_remains_nine(tmp_path: Path):
    root = tmp_path / "raw"
    make_one_part(root)
    result = _load_request_bound_raw_archive_unverified(root)
    assert len(result.rows) == 1
    with pytest.raises(ValueError, match="lacks its verified source receipt"):
        load_validated_neotoma_raw_archive(root)
    path = root / "manifest.json"
    manifest = json.loads(path.read_bytes())
    del manifest["request_bound_archive"]
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="part_count"):
        load_validated_neotoma_raw_archive(root)


@pytest.mark.parametrize(
    "field,value",
    [
        ("part_count", True),
        ("part_count", 20000),
        ("row_count", 2),
        ("rows_per_part", 0),
        ("request_bound_archive", "legacy"),
    ],
)
def test_v2_manifest_refuses_inconsistent_or_unbounded_parts(
    tmp_path: Path, field, value
):
    root = tmp_path / "raw"
    make_one_part(root)
    path = root / "manifest.json"
    manifest = json.loads(path.read_bytes())
    manifest[field] = value
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError):
        _load_request_bound_raw_archive_unverified(root)


def test_empty_v2_archive_is_explicit_and_bounded(tmp_path: Path):
    root = tmp_path / "raw"
    make_one_part(root)
    (root / "part-001.json").unlink()
    path = root / "manifest.json"
    manifest = json.loads(path.read_bytes())
    manifest["part_count"] = manifest["row_count"] = 0
    manifest["requested_dataset_ids"] = manifest["downloaded_dataset_ids"] = []
    manifest["requested_dataset_count"] = manifest["downloaded_dataset_count"] = 0
    manifest["parts"] = []
    path.write_text(json.dumps(manifest))
    assert not _load_request_bound_raw_archive_unverified(root).rows


def test_public_loader_requires_and_verifies_v2_receipt_for_one_part(tmp_path: Path):
    from bijux_pollenomics.collection.sources.neotoma.source_ownership.request_receipt import (
        build_request_receipt,
    )
    from bijux_pollenomics.collection.sources.neotoma.source_ownership.response_archive import (
        encode_responses,
    )

    root = tmp_path / "raw" / "downloads"
    root.parent.mkdir()
    make_one_part(root)
    inventory = {
        "retained_dataset_count": 1,
        "retained_rows": [
            {
                "site": {
                    "siteid": 1,
                    "collectionunitid": 1,
                    "datasets": [
                        {"datasetid": 1, "datasettype": "pollen", "database": "fixture"}
                    ],
                }
            }
        ],
    }
    inventory_bytes = json.dumps(inventory).encode()
    (root.parent / "neotoma_pollen_dataset_inventory.json").write_bytes(inventory_bytes)
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["selected_inventory_sha256"] = hashlib.sha256(inventory_bytes).hexdigest()
    responses = encode_responses({})
    manifest["request_response_sha256"] = hashlib.sha256(responses).hexdigest()
    manifest_bytes = json.dumps(manifest).encode()
    manifest_path.write_bytes(manifest_bytes)
    archive = _load_request_bound_raw_archive_unverified(root)
    response_path = root.parent / "neotoma_selected_request_responses.json"
    response_path.write_bytes(responses)
    receipt = build_request_receipt(
        inventory_bytes, manifest_bytes, responses, archive.rows
    )
    (root.parent / "neotoma_selected_download_dispositions.json").write_text(
        json.dumps(receipt)
    )
    rows, source_id = load_validated_neotoma_raw_archive(root)
    assert len(rows) == 1
    assert source_id == archive.source_snapshot_id
    response_path.write_bytes(responses + b" ")
    with pytest.raises(ValueError, match="response archive digest differs"):
        load_validated_neotoma_raw_archive(root)
