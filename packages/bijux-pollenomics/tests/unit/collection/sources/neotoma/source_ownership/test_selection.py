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


def test_legacy_outer_dataset_is_distinguished_from_missing_or_conflicting_claims():
    row = _download()
    del row["site"]["collectionunit"]["dataset"]
    result = reconcile_selected_downloads([_inventory()], [row])[0]
    assert result["status"] == "accepted"
    assert result["reason"] == "selected_owner_matches_legacy_outer_only"
    for value in (
        None,
        {},
        {
            "datasetid": 201,
            "datasettype": "diatom",
            "database": "European Pollen Database",
        },
    ):
        changed = deepcopy(row)
        changed["site"]["collectionunit"]["dataset"] = value
        assert (
            reconcile_selected_downloads([_inventory()], [changed])[0]["status"]
            == "quarantined"
        )
    row["site"]["dataset"]["database"] = "other"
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


@pytest.mark.parametrize("request_bound", [False, True])
def test_marked_archive_quarantine_blocks_only_owned_samples(tmp_path, request_bound):
    import hashlib
    import json
    from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
        assess_neotoma_pollen_screen,
    )
    from bijux_pollenomics.analysis.lra.materialization.reading import (
        read_neotoma_evidence,
    )
    from bijux_pollenomics.collection.sources.neotoma.production import (
        load_validated_neotoma_raw_archive,
    )
    from bijux_pollenomics.collection.sources.neotoma.country.decisions import (
        build_neotoma_site_country_decisions,
    )
    from bijux_pollenomics.analysis.lra.materialization.neotoma.frontier import (
        assess_neotoma_lra_frontier,
    )
    from bijux_pollenomics.analysis.lra.materialization.neotoma.series.projection import (
        build_neotoma_candidate_series,
    )
    from bijux_pollenomics.collection.sources.neotoma.relational import (
        build_neotoma_relational_snapshot,
    )
    from bijux_pollenomics.collection.sources.neotoma.materialization import (
        materialize_neotoma_relational_snapshot,
    )
    from tests.unit.analysis.lra.materialization.support import authorities

    raw, _ = authorities(tmp_path)
    manifest_path = raw / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    inventory_rows = []
    for identity, part_record in enumerate(manifest["parts"], start=1):
        part_path = raw / part_record["filename"]
        part = json.loads(part_path.read_bytes())
        site = part["rows"][0]["site"]
        site["dataset"].update(datasettype="pollen", database="fixture")
        site["collectionunit"]["dataset"].update(
            datasettype="pollen", database="fixture"
        )
        body = (json.dumps(part, indent=2) + "\n").encode()
        part_path.write_bytes(body)
        part_record["sha256"] = hashlib.sha256(body).hexdigest()
        inventory_rows.append(
            {
                "site": {
                    "siteid": 999 if identity == 1 else identity,
                    "collectionunitid": identity,
                    "datasets": [
                        {
                            "datasetid": identity,
                            "datasettype": "pollen",
                            "database": "fixture",
                        }
                    ],
                }
            }
        )
    inventory = {"retained_dataset_count": 9, "retained_rows": inventory_rows}
    inventory_bytes = (json.dumps(inventory, indent=2) + "\n").encode()
    (raw.parent / "neotoma_pollen_dataset_inventory.json").write_bytes(inventory_bytes)
    manifest["selected_inventory_sha256"] = hashlib.sha256(inventory_bytes).hexdigest()
    if request_bound:
        manifest["request_bound_archive"] = "neotoma-request-bound.v2"
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode()
    manifest_path.write_bytes(manifest_bytes)
    if request_bound:
        from bijux_pollenomics.collection.sources.neotoma.production.execution_api import (
            _load_request_bound_raw_archive_unverified,
        )

        archive = _load_request_bound_raw_archive_unverified(raw)
        raw_rows, source_id = list(archive.rows), archive.source_snapshot_id
    else:
        raw_rows, source_id = load_validated_neotoma_raw_archive(raw)
    dispositions = reconcile_selected_downloads(inventory_rows, raw_rows)
    receipt = {
        "schema_version": "neotoma-selected-download-dispositions.v1",
        "selected_inventory_sha256": hashlib.sha256(inventory_bytes).hexdigest(),
        "download_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "selected_dataset_count": 9,
        "download_row_count": 9,
        "accepted_download_count": 8,
        "dispositions": dispositions,
    }
    legacy_receipt = receipt
    if request_bound:
        from bijux_pollenomics.collection.sources.neotoma.source_ownership.request_receipt import (
            build_request_receipt,
        )
        from bijux_pollenomics.collection.sources.neotoma.source_ownership.response_archive import (
            encode_responses,
        )

        response_bytes = encode_responses({})
        (raw.parent / "neotoma_selected_request_responses.json").write_bytes(
            response_bytes
        )
        receipt = build_request_receipt(
            inventory_bytes, manifest_bytes, response_bytes, raw_rows
        )
    (raw.parent / "neotoma_selected_download_dispositions.json").write_text(
        json.dumps(receipt)
    )
    boundaries = {
        "Sweden": {
            "features": [
                {
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [[14, 59], [16, 59], [16, 61], [14, 61], [14, 59]]
                        ],
                    }
                }
            ]
        }
    }
    decisions = build_neotoma_site_country_decisions(
        raw_rows,
        boundaries,
        boundary_artifact_digest="sha256:fixture",
        boundary_version="fixture",
    )
    snapshot = build_neotoma_relational_snapshot(
        raw_rows,
        source_snapshot_id=source_id,
        build_id="owner-fixture",
        country_by_site_id=decisions,
    )
    normalized = tmp_path / "marked-normalized"
    materialize_neotoma_relational_snapshot(normalized, snapshot, rows_per_part=3)
    evidence = read_neotoma_evidence(raw, normalized)
    if request_bound:
        receipt_path = raw.parent / "neotoma_selected_download_dispositions.json"
        receipt_path.write_text(json.dumps(legacy_receipt))
        with pytest.raises(ValueError, match="lacks its verified source receipt"):
            read_neotoma_evidence(raw, normalized)
        receipt_path.write_text(json.dumps(receipt))
        evidence = read_neotoma_evidence(raw, normalized)
    report = assess_neotoma_pollen_screen(evidence).as_dict()
    assert report["selected_source_owner_evidence"]["accepted_datasets"] == 8
    assert report["selected_source_owner_evidence"]["quarantined_datasets"] == 1
    samples = {row["sample_id"]: row for row in report["sample_decisions"]}
    assert len(samples) == 9
    assert report["country_denominators"]["SE"]["samples"] == 9
    assert samples["neotoma:sample:100"]["country_code"] == "SE"
    rejected = assess_neotoma_lra_frontier(evidence, ["neotoma:sample:100"]).as_dict()
    assert rejected["selected_denominators"]["samples"] == 1
    assert rejected["selected_denominators"]["count_candidate_observations"] == 0
    assert rejected["selected_denominators"]["candidate_source_variables"] == 0
    assert (
        rejected["selected_denominators"][
            "samples_with_count_and_comparable_age_claims"
        ]
        == 0
    )
    rejected_series = build_neotoma_candidate_series(
        evidence, ["neotoma:sample:100"]
    ).as_dict()["series"][0]
    assert rejected_series["pollen_labelled_count_candidates"] == 0
    assert rejected_series["candidate_exact_source_units"] == []
    assert "selected_source_owner_not_accepted" in rejected_series["lra_reason_codes"]
    good = assess_neotoma_lra_frontier(evidence, ["neotoma:sample:200"]).as_dict()
    assert good["selected_denominators"]["count_candidate_observations"] > 0
    assert (
        "selected_source_owner_not_accepted"
        in samples["neotoma:sample:100"]["reason_codes"]
    )
    assert all(
        "selected_source_owner_not_accepted"
        not in samples[f"neotoma:sample:{i * 100}"]["reason_codes"]
        for i in range(2, 10)
    )
    owner_inputs = {
        "neotoma_pollen_dataset_inventory.json",
        "neotoma_selected_download_dispositions.json",
    }
    if request_bound:
        owner_inputs.add("neotoma_selected_request_responses.json")
    assert {
        entry["path"]
        for entry in evidence.input_records()
        if entry["authority"] == "selected_owner"
    } == owner_inputs
    inventory_path = raw.parent / "neotoma_pollen_dataset_inventory.json"
    inventory_path.write_bytes(inventory_path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Source authority changed"):
        evidence.assert_unchanged()


def test_legacy_inventory_is_locally_reconciled_without_fabricating_capture(
    tmp_path, monkeypatch
):
    import json
    from bijux_pollenomics.collection.sources.neotoma import collection
    from bijux_pollenomics.collection.sources.neotoma.source_ownership.receipt import (
        capture_legacy_archive_dispositions,
    )
    from tests.support.neotoma import country_boundaries

    inventory, downloads = (
        [_inventory(), _inventory(202, 21, 302)],
        [_download(), _download(202, 22, 302)],
    )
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
    archive = out / "raw/neotoma_pollen_dataset_downloads"
    manifest_path = archive / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    del manifest["selected_inventory_sha256"]
    manifest_path.write_text(json.dumps(manifest))
    result, files = capture_legacy_archive_dispositions(archive, downloads)
    assert result is not None and result["status"] == "legacy_local_reconciliation"
    assert [x["status"] for x in result["dispositions"]] == ["accepted", "quarantined"]
    assert len(files) == 1 and files[0][0] == "neotoma_pollen_dataset_inventory.json"
    (out / "raw/neotoma_pollen_dataset_inventory.json").unlink()
    assert capture_legacy_archive_dispositions(archive, downloads) == (None, ())


def test_screen_discloses_legacy_source_without_inventory(tmp_path):
    from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
        assess_neotoma_pollen_screen,
    )
    from bijux_pollenomics.analysis.lra.materialization.reading import (
        read_neotoma_evidence,
    )
    from tests.unit.analysis.lra.materialization.support import authorities

    raw, normalized = authorities(tmp_path)
    screen = assess_neotoma_pollen_screen(
        read_neotoma_evidence(raw, normalized)
    ).as_dict()
    assert screen["selected_source_owner_evidence"]["status"] == "legacy_unverified"
    assert "selected_source_owner_correspondence" in screen["claims_not_made"]
