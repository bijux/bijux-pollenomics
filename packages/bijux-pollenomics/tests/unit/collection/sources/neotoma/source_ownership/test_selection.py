"""Selected source-owner mismatches stay attributable and isolated."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.neotoma.source_ownership.selection import (
    reconcile_selected_downloads,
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
    unit = row["site"]["collectionunit"]
    unit["collectionunitid"] = unit_id
    row["site"]["dataset"]["database"] = "European Pollen Database"
    return row


def test_owner_change_quarantines_only_affected_dataset_and_preserves_input():
    inventory = [_inventory(), _inventory(202, 21, 302)]
    downloads = [_download(), _download(202, 22, 302)]
    before = deepcopy(downloads)
    outcomes = reconcile_selected_downloads(inventory, downloads)
    assert [(r["dataset_id"], r["status"]) for r in outcomes] == [
        (201, "accepted"),
        (202, "quarantined"),
    ]
    assert outcomes[1]["download_rows"] == [1]
    assert "site owner" in outcomes[1]["reason"]
    assert downloads == before


@pytest.mark.parametrize("change", ["unit", "type", "database", "outer"])
def test_each_source_owner_claim_is_bound(change):
    row = _download()
    site = row["site"]
    if change == "unit":
        site["collectionunit"]["collectionunitid"] = 777
    elif change == "type":
        site["collectionunit"]["dataset"]["datasettype"] = "diatom"
    elif change == "database":
        site["collectionunit"]["dataset"]["database"] = "other"
    else:
        site["dataset"]["datasettype"] = "diatom"
    assert (
        reconcile_selected_downloads([_inventory()], [row])[0]["status"]
        == "quarantined"
    )


def test_duplicate_inventory_owner_and_unbound_download_stay_explicit():
    row = _download()
    row["site"]["dataset"]["datasetid"] = 999
    results = reconcile_selected_downloads([_inventory(), _inventory()], [row])
    assert results[0]["reason"] == "selected_owner_missing_or_ambiguous"
    assert results[1]["reason"] == "dataset_identity_unavailable"


def test_reordering_only_changes_recorded_positions():
    inventories = [_inventory(), _inventory(202, 21, 302)]
    downloads = [_download(), _download(202, 21, 302)]
    forward = reconcile_selected_downloads(inventories, downloads)
    backward = reconcile_selected_downloads(inventories[::-1], downloads[::-1])
    assert [(x["dataset_id"], x["status"]) for x in forward] == [
        (x["dataset_id"], x["status"]) for x in backward
    ]
    assert [x["download_rows"] for x in backward] == [[1], [0]]


def test_missing_download_is_a_separate_unresolved_selected_owner():
    results = reconcile_selected_downloads(
        [_inventory(), _inventory(202, 21, 302)], [_download()]
    )
    assert [(x["dataset_id"], x["status"]) for x in results] == [
        (201, "accepted"),
        (202, "quarantined"),
    ]
    assert results[1]["reason"] == "download_missing_or_ambiguous"
