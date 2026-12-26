"""Bind the complete response population to a strict archive subset."""

import hashlib
import json

import pytest

from bijux_pollenomics.collection.sources.neotoma.source_ownership.request_receipt import (
    build_request_receipt,
)
from bijux_pollenomics.collection.sources.neotoma.source_ownership.response_archive import (
    encode_responses,
)
from tests.support.neotoma import download_row


def inputs():
    inventory = {
        "retained_dataset_count": 2,
        "retained_rows": [
            {
                "site": {
                    "siteid": 20,
                    "collectionunitid": 301,
                    "datasets": [
                        {
                            "datasetid": identity,
                            "datasettype": "pollen",
                            "database": "European Pollen Database",
                        }
                        for identity in (201, 202)
                    ],
                }
            }
        ],
    }
    inventory_bytes = json.dumps(inventory).encode()
    rows = [download_row(201), download_row(202)]
    for row in rows:
        row["site"]["siteid"] = 20
        row["site"]["collectionunit"]["collectionunitid"] = 301
        row["site"]["dataset"]["database"] = "European Pollen Database"
    rows[1]["site"]["dataset"]["datasetid"] = 999
    responses = encode_responses({202: [rows[1]]})
    manifest = json.dumps(
        {
            "request_bound_archive": "neotoma-request-bound.v2",
            "request_response_sha256": hashlib.sha256(responses).hexdigest(),
            "selected_inventory_sha256": hashlib.sha256(inventory_bytes).hexdigest(),
            "requested_dataset_ids": [201],
        }
    ).encode()
    return inventory_bytes, manifest, responses, rows


def test_receipt_retains_conflicting_response_outside_strict_archive():
    inventory, manifest, responses, rows = inputs()
    receipt = build_request_receipt(inventory, manifest, responses, rows[:1])
    assert receipt["selected_dataset_count"] == 2
    assert receipt["archived_dataset_count"] == receipt["accepted_dataset_count"] == 1
    assert [x["status"] for x in receipt["dispositions"]] == ["accepted", "quarantined"]


def test_receipt_refuses_wrong_strict_population_and_changed_archived_row():
    inventory, manifest, responses, rows = inputs()
    with pytest.raises(ValueError, match="request population differs"):
        build_request_receipt(inventory, manifest, responses, rows)
    changed = json.loads(manifest)
    changed["requested_dataset_ids"] = [201, 202]
    with pytest.raises(ValueError, match="request population differs"):
        build_request_receipt(
            inventory, json.dumps(changed).encode(), responses, rows[:1]
        )


def test_owner_conflict_stays_in_strict_identity_archive_but_is_not_admitted():
    inventory, _, _, rows = inputs()
    rows[1]["site"]["dataset"]["datasetid"] = 202
    rows[1]["site"]["siteid"] = 777
    responses = encode_responses({})
    manifest = json.dumps(
        {
            "request_bound_archive": "neotoma-request-bound.v2",
            "request_response_sha256": hashlib.sha256(responses).hexdigest(),
            "selected_inventory_sha256": hashlib.sha256(inventory).hexdigest(),
            "requested_dataset_ids": [201, 202],
        }
    ).encode()
    receipt = build_request_receipt(inventory, manifest, responses, rows)
    assert receipt["archived_dataset_count"] == 2
    assert receipt["accepted_dataset_count"] == 1
    assert receipt["dispositions"][1]["status"] == "quarantined"


def test_marked_reader_verifies_v2_responses_and_exposes_their_digest(tmp_path):
    from bijux_pollenomics.collection.sources.neotoma.source_ownership.receipt import (
        capture_marked_archive_dispositions,
    )

    inventory, manifest, responses, rows = inputs()
    root = tmp_path / "raw" / "downloads"
    root.mkdir(parents=True)
    (root / "manifest.json").write_bytes(manifest)
    (root.parent / "neotoma_pollen_dataset_inventory.json").write_bytes(inventory)
    response_path = root.parent / "neotoma_selected_request_responses.json"
    response_path.write_bytes(responses)
    receipt = build_request_receipt(inventory, manifest, responses, rows[:1])
    (root.parent / "neotoma_selected_download_dispositions.json").write_text(
        json.dumps(receipt)
    )
    result, files = capture_marked_archive_dispositions(root, rows[:1])
    assert result == receipt
    assert dict(files)[response_path.name] == hashlib.sha256(responses).hexdigest()
    response_path.write_bytes(responses + b" ")
    with pytest.raises(ValueError, match="response archive digest differs"):
        capture_marked_archive_dispositions(root, rows[:1])


def test_matching_response_cannot_be_hidden_in_exception_archive():
    inventory, _, _, rows = inputs()
    rows[1]["site"]["dataset"]["datasetid"] = 202
    responses = encode_responses({202: [rows[1]]})
    manifest = json.dumps(
        {
            "request_bound_archive": "neotoma-request-bound.v2",
            "request_response_sha256": hashlib.sha256(responses).hexdigest(),
            "selected_inventory_sha256": hashlib.sha256(inventory).hexdigest(),
            "requested_dataset_ids": [201],
        }
    ).encode()
    with pytest.raises(ValueError, match="strict archive differs"):
        build_request_receipt(inventory, manifest, responses, rows[:1])


def test_v2_archive_writer_requires_inventory_and_marks_explicit_schema(tmp_path):
    from bijux_pollenomics.collection.sources.neotoma.collection import (
        write_neotoma_download_archive,
    )

    row = download_row(201)
    with pytest.raises(ValueError, match="requires a selected inventory digest"):
        write_neotoma_download_archive(
            tmp_path,
            requested_dataset_ids=[201],
            downloaded_dataset_ids=[201],
            download_rows=[row],
            request_bound=True,
        )
    manifest = write_neotoma_download_archive(
        tmp_path,
        requested_dataset_ids=[201],
        downloaded_dataset_ids=[201],
        download_rows=[row],
        request_bound=True,
        selected_inventory_sha256="a" * 64,
        request_response_sha256="b" * 64,
    )
    result = json.loads(manifest.read_bytes())
    assert result["request_bound_archive"] == "neotoma-request-bound.v2"
    assert result["selected_inventory_sha256"] == "a" * 64
    assert result["request_response_sha256"] == "b" * 64


def test_v2_receipt_retains_inventory_occurrence_without_dataset_identity():
    inventory, manifest, responses, rows = inputs()
    payload = json.loads(inventory)
    payload["retained_rows"].append({"site": {"datasets": [{}]}})
    inventory = json.dumps(payload).encode()
    updated_manifest = json.loads(manifest)
    updated_manifest["selected_inventory_sha256"] = hashlib.sha256(
        inventory
    ).hexdigest()
    result = build_request_receipt(
        inventory, json.dumps(updated_manifest).encode(), responses, rows[:1]
    )
    unresolved = [
        item
        for item in result["dispositions"]
        if item["status"] == "unresolved_inventory"
    ]
    assert len(unresolved) == 1
    assert "dataset_id" not in unresolved[0]


def test_changed_exception_cannot_reuse_source_snapshot_identity(tmp_path):
    from copy import deepcopy

    from bijux_pollenomics.collection.sources.neotoma.collection import (
        write_neotoma_download_archive,
    )
    from bijux_pollenomics.collection.sources.neotoma.production import (
        load_validated_neotoma_raw_archive,
    )

    inventory, _, _, rows = inputs()
    changed = deepcopy(rows[1])
    changed["site"]["dataset"]["datasetid"] = 998
    identities = []
    manifests = []
    for label, exceptional in (("first", rows[1]), ("second", changed)):
        raw = tmp_path / label / "raw"
        raw.mkdir(parents=True)
        (raw / "neotoma_pollen_dataset_inventory.json").write_bytes(inventory)
        responses = encode_responses({202: [exceptional]})
        response_path = raw / "neotoma_selected_request_responses.json"
        response_path.write_bytes(responses)
        archive_manifest = write_neotoma_download_archive(
            raw,
            requested_dataset_ids=[201],
            downloaded_dataset_ids=[201],
            download_rows=rows[:1],
            selected_inventory_sha256=hashlib.sha256(inventory).hexdigest(),
            request_bound=True,
            request_response_sha256=hashlib.sha256(responses).hexdigest(),
        )
        manifest_bytes = archive_manifest.read_bytes()
        receipt = build_request_receipt(inventory, manifest_bytes, responses, rows[:1])
        (raw / "neotoma_selected_download_dispositions.json").write_text(
            json.dumps(receipt)
        )
        _, identity = load_validated_neotoma_raw_archive(archive_manifest.parent)
        identities.append(identity)
        manifests.append(json.loads(manifest_bytes))
        response_path.write_bytes(
            encode_responses({202: [changed if label == "first" else rows[1]]})
        )
        with pytest.raises(ValueError, match="response archive digest differs"):
            load_validated_neotoma_raw_archive(archive_manifest.parent)
    assert identities[0] != identities[1]
    for manifest in manifests:
        manifest.pop("request_response_sha256")
    assert manifests[0] == manifests[1]
