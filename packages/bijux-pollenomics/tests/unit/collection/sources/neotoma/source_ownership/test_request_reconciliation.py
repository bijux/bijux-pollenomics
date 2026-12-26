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
