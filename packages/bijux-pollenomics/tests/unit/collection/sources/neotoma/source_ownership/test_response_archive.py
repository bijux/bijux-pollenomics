"""A source response archive preserves unresolved and conflicting records."""

import json

import pytest

from bijux_pollenomics.collection.sources.neotoma.source_ownership.response_archive import (
    decode_responses,
    encode_responses,
)
from tests.support.neotoma import download_row


def test_response_archive_retains_conflicts_empty_and_repeated_occurrences():
    row = download_row(201)
    row["site"]["dataset"]["datasetid"] = 202
    batches = {201: [row, row], 202: []}
    encoded = encode_responses(batches)
    assert decode_responses(encoded, requested_dataset_ids=[201, 202]) == batches
    assert encoded == encode_responses(batches)


def test_response_archive_refuses_changed_rows_and_duplicate_requests():
    archive = json.loads(encode_responses({201: [download_row(201)]}))
    archive["entries"][0]["rows"][0]["site"]["siteid"] = 9
    with pytest.raises(ValueError, match="differs from retained response"):
        decode_responses(json.dumps(archive).encode(), requested_dataset_ids=[201])
    archive = json.loads(encode_responses({201: [download_row(201)]}))
    archive["entries"].append(archive["entries"][0])
    with pytest.raises(ValueError, match="duplicated"):
        decode_responses(json.dumps(archive).encode(), requested_dataset_ids=[201])


def test_response_archive_requires_complete_request_population():
    encoded = encode_responses({201: [download_row(201)]})
    with pytest.raises(ValueError, match="population differs"):
        decode_responses(encoded, requested_dataset_ids=[201, 202])
    with pytest.raises(ValueError, match="unique and ordered"):
        decode_responses(encoded, requested_dataset_ids=[201, 201])


def test_response_archive_requires_externally_bound_owned_bytes(tmp_path):
    from bijux_pollenomics.core.filesystem import OwnedTreeWriter
    from bijux_pollenomics.collection.sources.neotoma.source_ownership.response_archive import (
        read_responses,
        write_responses,
    )

    root = tmp_path / "owned"
    batches = {201: [download_row(201)]}
    with OwnedTreeWriter(root, max_bytes=100000, max_files=1) as writer:
        digest = write_responses(writer, "responses.json", batches)
    path = root / "responses.json"
    assert (
        read_responses(
            path, expected_sha256=digest, requested_dataset_ids=[201], max_bytes=100000
        )
        == batches
    )
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="digest differs"):
        read_responses(
            path, expected_sha256=digest, requested_dataset_ids=[201], max_bytes=100000
        )
