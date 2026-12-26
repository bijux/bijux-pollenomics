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
    assert outcomes[1]["expected_owner"] == {
        "dataset_id": 202,
        "site_id": 21,
        "collection_unit_id": 302,
        "dataset_type": "pollen",
        "database": "European Pollen Database",
    }
    assert "site owner" in outcomes[1]["reason"]
    assert downloads == before


@pytest.mark.parametrize(
    "change", ["unit", "type", "database", "outer", "outer_database"]
)
def test_each_source_owner_claim_is_bound(change):
    row = _download()
    site = row["site"]
    if change == "unit":
        site["collectionunit"]["collectionunitid"] = 777
    elif change == "type":
        site["collectionunit"]["dataset"]["datasettype"] = "diatom"
    elif change == "database":
        site["collectionunit"]["dataset"]["database"] = "other"
    elif change == "outer_database":
        site["dataset"]["database"] = "other"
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


def test_collector_preserves_quarantined_download_and_excludes_its_site(
    tmp_path, monkeypatch
):
    import hashlib
    import json
    from bijux_pollenomics.collection.sources.neotoma import collection
    from tests.support.neotoma import country_boundaries

    inventory = [_inventory(), _inventory(202, 21, 302)]
    downloads = [_download(), _download(202, 22, 302)]
    monkeypatch.setattr(
        collection, "fetch_neotoma_dataset_inventory_rows", lambda bbox: inventory
    )
    monkeypatch.setattr(
        collection, "filter_neotoma_dataset_inventory_rows", lambda rows, **kwargs: rows
    )
    monkeypatch.setattr(
        collection, "fetch_neotoma_dataset_download_rows", lambda ids: downloads
    )
    out = tmp_path / "neotoma"
    collection.collect_neotoma_data(out, country_boundaries(), (0, 0, 5, 5))
    disposition = json.loads(
        (out / "raw/neotoma_selected_download_dispositions.json").read_bytes()
    )
    sites = json.loads((out / "raw/neotoma_pollen_sites.json").read_bytes())
    archive = json.loads(
        (out / "raw/neotoma_pollen_dataset_downloads/manifest.json").read_bytes()
    )
    assert (
        disposition["selected_inventory_sha256"]
        == hashlib.sha256(
            (out / "raw/neotoma_pollen_dataset_inventory.json").read_bytes()
        ).hexdigest()
    )
    assert (
        disposition["download_manifest_sha256"]
        == hashlib.sha256(
            (out / "raw/neotoma_pollen_dataset_downloads/manifest.json").read_bytes()
        ).hexdigest()
    )
    assert disposition["selected_dataset_count"] == 2
    assert disposition["download_row_count"] == 2
    assert disposition["accepted_download_count"] == 1
    assert [item["status"] for item in disposition["dispositions"]] == [
        "accepted",
        "quarantined",
    ]
    assert sites["dataset_count"] == 1
    assert [site["siteid"] for site in sites["rows"]] == [20]
    assert archive["requested_dataset_ids"] == [201, 202]
    assert archive["downloaded_dataset_ids"] == [201, 202]


def test_non_pollen_inventory_and_matching_download_are_not_admitted():
    inventory = _inventory()
    inventory["site"]["datasets"][0]["datasettype"] = "diatom"
    row = _download()
    row["site"]["dataset"]["datasettype"] = "diatom"
    row["site"]["collectionunit"]["dataset"]["datasettype"] = "diatom"
    assert (
        reconcile_selected_downloads([inventory], [row])[0]["status"] == "quarantined"
    )


def test_disposition_receipt_is_recomputed_and_rejects_changed_source(
    tmp_path, monkeypatch
):
    import json
    from bijux_pollenomics.collection.sources.neotoma import collection
    from bijux_pollenomics.collection.sources.neotoma.source_ownership.receipt import (
        verify_selected_download_receipt,
    )
    from tests.support.neotoma import country_boundaries

    inventory = [_inventory(), _inventory(202, 21, 302)]
    downloads = [_download(), _download(202, 22, 302)]
    monkeypatch.setattr(
        collection, "fetch_neotoma_dataset_inventory_rows", lambda bbox: inventory
    )
    monkeypatch.setattr(
        collection, "filter_neotoma_dataset_inventory_rows", lambda rows, **kwargs: rows
    )
    monkeypatch.setattr(
        collection, "fetch_neotoma_dataset_download_rows", lambda ids: downloads
    )
    out = tmp_path / "neotoma"
    collection.collect_neotoma_data(out, country_boundaries(), (0, 0, 5, 5))
    raw = out / "raw"
    selected = (raw / "neotoma_pollen_dataset_inventory.json").read_bytes()
    manifest = (raw / "neotoma_pollen_dataset_downloads/manifest.json").read_bytes()
    receipt = (raw / "neotoma_selected_download_dispositions.json").read_bytes()
    assert (
        verify_selected_download_receipt(selected, manifest, receipt, downloads)[
            "accepted_download_count"
        ]
        == 1
    )
    changed = deepcopy(downloads)
    changed[1]["site"]["siteid"] = 21
    with pytest.raises(ValueError, match="disposition differs"):
        verify_selected_download_receipt(selected, manifest, receipt, changed)
    missing_marker = json.loads(manifest)
    del missing_marker["selected_inventory_sha256"]
    with pytest.raises(ValueError, match="selected inventory differs"):
        verify_selected_download_receipt(
            selected, json.dumps(missing_marker).encode(), receipt, downloads
        )
    bad_manifest = json.loads(manifest)
    bad_manifest["selected_inventory_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="selected inventory differs"):
        verify_selected_download_receipt(
            selected, json.dumps(bad_manifest).encode(), receipt, downloads
        )
    false_receipt = json.loads(receipt)
    false_receipt["accepted_download_count"] = 2
    with pytest.raises(ValueError, match="disposition differs"):
        verify_selected_download_receipt(
            selected, manifest, json.dumps(false_receipt).encode(), downloads
        )


def test_marked_archive_requires_its_recomputable_owner_evidence(tmp_path, monkeypatch):
    from bijux_pollenomics.collection.sources.neotoma import collection
    from bijux_pollenomics.collection.sources.neotoma.source_ownership.receipt import (
        read_marked_archive_dispositions,
    )
    from tests.support.neotoma import country_boundaries

    inventory, downloads = [_inventory()], [_download()]
    monkeypatch.setattr(
        collection, "fetch_neotoma_dataset_inventory_rows", lambda bbox: inventory
    )
    monkeypatch.setattr(
        collection, "filter_neotoma_dataset_inventory_rows", lambda rows, **kwargs: rows
    )
    monkeypatch.setattr(
        collection, "fetch_neotoma_dataset_download_rows", lambda ids: downloads
    )
    out = tmp_path / "neotoma"
    collection.collect_neotoma_data(out, country_boundaries(), (0, 0, 5, 5))
    raw = out / "raw"
    archive = raw / "neotoma_pollen_dataset_downloads"
    result = read_marked_archive_dispositions(archive, downloads)
    assert result is not None and result["accepted_download_count"] == 1
    (raw / "neotoma_selected_download_dispositions.json").unlink()
    with pytest.raises((ValueError, OSError)):
        read_marked_archive_dispositions(archive, downloads)


def test_unmarked_archive_remains_explicitly_unverified(tmp_path):
    import json
    from bijux_pollenomics.collection.sources.neotoma.source_ownership.receipt import (
        read_marked_archive_dispositions,
    )

    archive = tmp_path / "archive"
    archive.mkdir()
    (archive / "manifest.json").write_text(json.dumps({"source": "Neotoma"}))
    assert read_marked_archive_dispositions(archive, []) is None
