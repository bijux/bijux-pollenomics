"""Request attribution preserves ambiguous and repeated responses."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.neotoma.source_ownership.request_capture import (
    request_capture,
)
from tests.support.neotoma import download_row


def test_request_capture_preserves_occurrences_and_content_identity():
    row = download_row(201)
    before = deepcopy(row)
    result = request_capture(201, [row, row])
    assert result["coverage_status"] == "conflict"
    assert [item["ordinal"] for item in result["occurrences"]] == [0, 1]
    assert (
        result["occurrences"][0]["decoded_sha256"]
        == result["occurrences"][1]["decoded_sha256"]
    )
    assert row == before
    assert request_capture(201, [row])["coverage_status"] == "matched"


def test_request_capture_keeps_missing_and_contradictory_ids_distinct():
    row = download_row(201)
    row["site"]["dataset"]["datasetid"] = 202
    result = request_capture(201, [row])
    assert result["coverage_status"] == "conflict"
    assert result["occurrences"][0]["request_relation"] == "identity_conflicting_paths"
    row["site"]["collectionunit"]["dataset"]["datasetid"] = 202
    result = request_capture(201, [row])
    assert result["coverage_status"] == "conflict"
    assert result["occurrences"][0]["source_dataset_id"] == 202
    assert request_capture(201, [])["coverage_status"] == "unresolved"


def test_request_capture_refuses_invalid_request_and_non_json_rows():
    for value in (True, 0, -1):
        with pytest.raises(ValueError):
            request_capture(value, [])
    with pytest.raises(ValueError):
        request_capture(201, [{"bad": float("nan")}])


def test_request_capture_marks_malformed_present_identity_unresolved():
    row = download_row(201)
    row["site"]["dataset"]["datasetid"] = True
    result = request_capture(201, [row])
    assert result["coverage_status"] == "unresolved"
    assert result["occurrences"][0]["identity_paths"]["site.dataset"] is None
    assert result["occurrences"][0]["request_relation"] == "identity_unresolved"


def test_request_capture_binds_every_decoded_field():
    row = download_row(201)
    original = request_capture(201, [row])
    row["site"]["siteid"] = 987
    changed = request_capture(201, [row])
    assert original["coverage_status"] == changed["coverage_status"] == "matched"
    assert (
        original["occurrences"][0]["decoded_sha256"]
        != changed["occurrences"][0]["decoded_sha256"]
    )


def test_request_capture_discloses_absent_and_malformed_paths():
    row = download_row(201)
    del row["site"]["collectionunit"]["dataset"]
    single = request_capture(201, [row])
    assert single["coverage_status"] == "matched"
    assert single["occurrences"][0]["observed_identity_paths"] == ["site.dataset"]
    row["site"]["collectionunit"]["dataset"] = None
    malformed = request_capture(201, [row])
    assert malformed["coverage_status"] == "unresolved"
    assert (
        malformed["occurrences"][0]["identity_paths"]["site.collectionunit.dataset"]
        is None
    )


def test_capture_verification_refuses_changed_or_reordered_occurrences():
    from bijux_pollenomics.collection.sources.neotoma.source_ownership.request_capture import (
        verify_request_capture,
    )

    first = download_row(201)
    second = download_row(202)
    receipt = request_capture(201, [first, second])
    verify_request_capture(receipt, [first, second])
    for rows in ([second, first], [first], [first, download_row(203)]):
        with pytest.raises(ValueError, match="differs from retained response"):
            verify_request_capture(receipt, rows)
    altered = deepcopy(receipt)
    altered["occurrences"][0]["decoded_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="differs from retained response"):
        verify_request_capture(altered, [first, second])


def test_decoded_response_can_be_retained_before_strict_admission():
    from bijux_pollenomics.collection.sources.neotoma.client import (
        fetch_neotoma_dataset_download_row,
        fetch_neotoma_dataset_response,
    )

    row = download_row(201)
    row["site"]["dataset"]["datasetid"] = 202
    options = {
        "fetch_json_fn": lambda *args, **kwargs: {"data": [row]},
        "neotoma_data_url": "https://example.invalid",
        "request_timeout_seconds": 1.0,
        "download_retries": 1,
    }
    unadmitted = fetch_neotoma_dataset_response(201, **options)
    receipt = request_capture(201, unadmitted)
    assert receipt["coverage_status"] == "conflict"
    assert unadmitted == [row]
    with pytest.raises(ValueError, match="Neotoma"):
        fetch_neotoma_dataset_download_row(201, **options)


def test_response_batches_preserve_request_association_and_every_occurrence():
    from bijux_pollenomics.collection.sources.neotoma.client import (
        fetch_neotoma_dataset_responses,
    )

    first = download_row(202)
    second = download_row(202)
    rows = {201: [first, second], 202: []}
    result = fetch_neotoma_dataset_responses(
        [202, 201],
        download_workers=2,
        fetch_response_fn=lambda identity: rows[identity],
    )
    assert result == rows
    assert request_capture(201, result[201])["coverage_status"] == "conflict"
    assert request_capture(202, result[202])["coverage_status"] == "unresolved"
