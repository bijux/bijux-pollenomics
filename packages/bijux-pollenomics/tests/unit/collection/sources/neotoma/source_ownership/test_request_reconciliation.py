"""Keep selected owners attached to the actual request producing each response."""

import pytest

from bijux_pollenomics.collection.sources.neotoma.source_ownership.request_reconciliation import (
    reconcile_request_batches,
)
from tests.support.neotoma import download_row


def _inventory(dataset_id=201, site_id=20, unit_id=301):
    return {
        "site": {
            "siteid": site_id,
            "collectionunitid": unit_id,
            "datasets": [
                {
                    "datasetid": dataset_id,
                    "datasettype": "pollen",
                    "database": "European Pollen Database",
                }
            ],
        }
    }


def _download(dataset_id=201, site_id=20, unit_id=301):
    row = download_row(dataset_id)
    row["site"]["siteid"] = site_id
    row["site"]["collectionunit"]["collectionunitid"] = unit_id
    row["site"]["dataset"]["database"] = "European Pollen Database"
    return row


def test_swapped_responses_cannot_be_reassigned_by_embedded_dataset_id():
    inventory = [_inventory(), _inventory(202, 21, 302)]
    batches = {201: [_download(202, 21, 302)], 202: [_download()]}
    outcomes = reconcile_request_batches(inventory, batches)
    assert [item["status"] for item in outcomes] == ["quarantined", "quarantined"]
    assert all(item["reason"] == "request_response_conflict" for item in outcomes)
    assert [item["request_capture"]["requested_dataset_id"] for item in outcomes] == [
        201,
        202,
    ]


def test_unchanged_site_change_and_missing_response_have_distinct_dispositions():
    inventory = [_inventory(), _inventory(202, 21, 302)]
    accepted = reconcile_request_batches(
        inventory, {201: [_download()], 202: [_download(202, 21, 302)]}
    )
    assert [item["status"] for item in accepted] == ["accepted", "accepted"]
    changed = reconcile_request_batches(
        inventory, {201: [_download()], 202: [_download(202, 22, 302)]}
    )
    assert [item["status"] for item in changed] == ["accepted", "quarantined"]
    assert "site owner" in changed[1]["reason"]
    missing = reconcile_request_batches(inventory, {201: [_download()], 202: []})
    assert missing[1]["reason"] == "request_response_unresolved"
    with pytest.raises(ValueError, match="selected inventory"):
        reconcile_request_batches(inventory, {201: [_download()]})


def test_text_dataset_identity_is_retained_but_not_admitted_to_strict_archive():
    row = _download()
    row["site"]["dataset"]["datasetid"] = "201"
    row["site"]["collectionunit"]["dataset"]["datasetid"] = "201"
    outcome = reconcile_request_batches([_inventory()], {201: [row]})[0]
    assert outcome["request_capture"]["coverage_status"] == "matched"
    assert not outcome["request_capture"]["strict_archive_eligible"]
    assert outcome["status"] == "quarantined"
    assert outcome["reason"] == "strict_source_identity_unavailable"


def test_nested_only_legacy_is_distinct_from_present_malformed_outer():
    row = _download()
    del row["site"]["dataset"]
    outcome = reconcile_request_batches([_inventory()], {201: [row]})[0]
    assert outcome["status"] == "accepted"
    assert outcome["reason"] == "selected_owner_matches_legacy_nested_only"
    row["site"]["dataset"] = None
    outcome = reconcile_request_batches([_inventory()], {201: [row]})[0]
    assert outcome["status"] == "quarantined"
