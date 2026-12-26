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
        collection,
        "fetch_neotoma_dataset_response_batches",
        lambda ids: {
            identity: [row] for identity, row in zip(ids, downloads, strict=True)
        },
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
    assert disposition["archived_dataset_count"] == 2
    assert disposition["accepted_dataset_count"] == 1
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
        read_marked_archive_dispositions,
    )
    from bijux_pollenomics.collection.sources.neotoma.source_ownership.request_receipt import (
        build_request_receipt,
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
        collection,
        "fetch_neotoma_dataset_response_batches",
        lambda ids: {
            identity: [row] for identity, row in zip(ids, downloads, strict=True)
        },
    )
    out = tmp_path / "neotoma"
    collection.collect_neotoma_data(out, country_boundaries(), (0, 0, 5, 5))
    raw = out / "raw"
    selected = (raw / "neotoma_pollen_dataset_inventory.json").read_bytes()
    manifest = (raw / "neotoma_pollen_dataset_downloads/manifest.json").read_bytes()
    receipt_path = raw / "neotoma_selected_download_dispositions.json"
    receipt = json.loads(receipt_path.read_bytes())
    responses = (raw / "neotoma_selected_request_responses.json").read_bytes()
    archive = raw / "neotoma_pollen_dataset_downloads"
    assert build_request_receipt(selected, manifest, responses, downloads) == receipt
    assert receipt["accepted_dataset_count"] == 1
    changed = deepcopy(downloads)
    changed[1]["site"]["siteid"] = 21
    with pytest.raises(ValueError, match="disposition differs"):
        read_marked_archive_dispositions(archive, changed)
    for marker in (None, "0" * 64):
        bad_manifest = json.loads(manifest)
        if marker is None:
            del bad_manifest["selected_inventory_sha256"]
        else:
            bad_manifest["selected_inventory_sha256"] = marker
        with pytest.raises(ValueError, match="inventory digest differs"):
            build_request_receipt(
                selected, json.dumps(bad_manifest).encode(), responses, downloads
            )
    receipt["accepted_dataset_count"] = 2
    receipt_path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="disposition differs"):
        read_marked_archive_dispositions(archive, downloads)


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
        collection,
        "fetch_neotoma_dataset_response_batches",
        lambda ids: {
            identity: [row] for identity, row in zip(ids, downloads, strict=True)
        },
    )
    out = tmp_path / "neotoma"
    collection.collect_neotoma_data(out, country_boundaries(), (0, 0, 5, 5))
    raw = out / "raw"
    archive = raw / "neotoma_pollen_dataset_downloads"
    result = read_marked_archive_dispositions(archive, downloads)
    assert result is not None and result["accepted_dataset_count"] == 1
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

    from bijux_pollenomics.analysis.lra.materialization.neotoma.frontier import (
        assess_neotoma_lra_frontier,
    )
    from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
        assess_neotoma_pollen_screen,
    )
    from bijux_pollenomics.analysis.lra.materialization.neotoma.series.projection import (
        build_neotoma_candidate_series,
    )
    from bijux_pollenomics.analysis.lra.materialization.reading import (
        read_neotoma_evidence,
    )
    from bijux_pollenomics.collection.sources.neotoma.country.decisions import (
        build_neotoma_site_country_decisions,
    )
    from bijux_pollenomics.collection.sources.neotoma.materialization import (
        materialize_neotoma_relational_snapshot,
    )
    from bijux_pollenomics.collection.sources.neotoma.production import (
        load_validated_neotoma_raw_archive,
    )
    from bijux_pollenomics.collection.sources.neotoma.relational import (
        build_neotoma_relational_snapshot,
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
        from bijux_pollenomics.collection.sources.neotoma.source_ownership.response_archive import (
            encode_responses,
        )

        manifest["request_bound_archive"] = "neotoma-request-bound.v2"
        manifest["request_response_sha256"] = hashlib.sha256(
            encode_responses({})
        ).hexdigest()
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
    if request_bound:
        assert report["selected_source_owner_evidence"]["selected_datasets"] == 9
        assert (
            report["selected_source_owner_evidence"][
                "datasets_without_materialized_source"
            ]
            == 0
        )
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
        collection,
        "fetch_neotoma_dataset_response_batches",
        lambda ids: {
            identity: [row] for identity, row in zip(ids, downloads, strict=True)
        },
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


def test_collector_preserves_conflicting_identity_under_its_actual_request(
    tmp_path, monkeypatch
):
    import json

    from bijux_pollenomics.collection.sources.neotoma import collection
    from bijux_pollenomics.collection.sources.neotoma.production import (
        load_validated_neotoma_raw_archive,
    )
    from bijux_pollenomics.collection.sources.neotoma.source_ownership.response_archive import (
        decode_responses,
    )
    from tests.support.neotoma import country_boundaries

    inventory = [_inventory(), _inventory(202, 21, 302)]
    first, conflict = _download(), _download(202, 21, 302)
    conflict["site"]["dataset"]["datasetid"] = 999
    monkeypatch.setattr(
        collection, "fetch_neotoma_dataset_inventory_rows", lambda bbox: inventory
    )
    monkeypatch.setattr(
        collection, "filter_neotoma_dataset_inventory_rows", lambda rows, **kwargs: rows
    )
    monkeypatch.setattr(
        collection,
        "fetch_neotoma_dataset_response_batches",
        lambda ids: {201: [first], 202: [conflict]},
    )
    out = tmp_path / "neotoma"
    collection.collect_neotoma_data(out, country_boundaries(), (0, 0, 5, 5))
    raw = out / "raw"
    receipt = json.loads(
        (raw / "neotoma_selected_download_dispositions.json").read_bytes()
    )
    assert receipt["selected_dataset_count"] == 2
    assert receipt["archived_dataset_count"] == receipt["accepted_dataset_count"] == 1
    assert [item["status"] for item in receipt["dispositions"]] == [
        "accepted",
        "quarantined",
    ]
    responses = (raw / "neotoma_selected_request_responses.json").read_bytes()
    assert decode_responses(responses, requested_dataset_ids=[202]) == {202: [conflict]}
    rows, source_id = load_validated_neotoma_raw_archive(
        raw / "neotoma_pollen_dataset_downloads"
    )
    assert rows == [first]
    from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
        assess_neotoma_pollen_screen,
    )
    from bijux_pollenomics.analysis.lra.materialization.reading import (
        read_neotoma_evidence,
    )
    from bijux_pollenomics.collection.sources.neotoma.country.decisions import (
        build_neotoma_site_country_decisions,
    )
    from bijux_pollenomics.collection.sources.neotoma.materialization import (
        materialize_neotoma_relational_snapshot,
    )
    from bijux_pollenomics.collection.sources.neotoma.relational import (
        build_neotoma_relational_snapshot,
    )

    decisions = build_neotoma_site_country_decisions(
        rows,
        country_boundaries(),
        boundary_artifact_digest="sha256:fixture",
        boundary_version="fixture",
    )
    snapshot = build_neotoma_relational_snapshot(
        rows,
        source_snapshot_id=source_id,
        build_id="fixture",
        country_by_site_id=decisions,
    )
    normalized = tmp_path / "normalized"
    materialize_neotoma_relational_snapshot(normalized, snapshot, rows_per_part=3)
    evidence = read_neotoma_evidence(
        raw / "neotoma_pollen_dataset_downloads", normalized
    )
    disclosure = assess_neotoma_pollen_screen(evidence).as_dict()[
        "selected_source_owner_evidence"
    ]
    assert disclosure["selected_datasets"] == 2
    assert disclosure["datasets_without_materialized_source"] == 1
    assert disclosure["sample_denominator_scope"] == "materialized_source_datasets_only"
    assert "sample_counts_of_unmaterialized_datasets" in disclosure["claims_not_made"]
    from bijux_pollenomics.collection.sources.neotoma.roundtrip import (
        audit_neotoma_roundtrip,
    )

    audit = audit_neotoma_roundtrip(
        raw / "neotoma_pollen_dataset_downloads", normalized
    )
    assert audit["raw_part_count"] == 1
    assert audit["status_scope"] == "strict_archive_and_selected_owner_correspondence"
    assert audit["status"] == "refused"
    assert audit["selected_owner_correspondence"] == {
        "selected_datasets": 2,
        "identified_selected_datasets": 2,
        "unresolved_inventory_occurrences": 0,
        "strict_archive_datasets": 1,
        "accepted_datasets": 1,
        "scientific_admission": "not_asserted",
    }

    from bijux_pollenomics.collection.sources.neotoma.lineage import (
        build_neotoma_compact_lineage,
    )

    lineage = build_neotoma_compact_lineage(
        compact_geojson_path=out / "normalized/nordic_pollen_sites.geojson",
        relational_root=normalized,
        raw_archive_root=raw / "neotoma_pollen_dataset_downloads",
    )
    assert lineage["status"] == "complete"
    assert lineage["unmaterialized_quarantined_site_ids"] == ["neotoma:site:21"]
    assert lineage["summary"]["unmaterialized_quarantined_site_count"] == 1

    import hashlib
    import shutil

    from bijux_pollenomics.collection.sources.neotoma.source_ownership.request_receipt import (
        build_request_receipt,
    )

    altered_raw = tmp_path / "unresolved-raw"
    shutil.copytree(raw, altered_raw)
    inventory_path = altered_raw / "neotoma_pollen_dataset_inventory.json"
    inventory_document = json.loads(inventory_path.read_bytes())
    inventory_document["retained_rows"].append({"site": {"datasets": [{}]}})
    inventory_bytes = json.dumps(inventory_document).encode()
    inventory_path.write_bytes(inventory_bytes)
    archive_root = altered_raw / "neotoma_pollen_dataset_downloads"
    manifest_path = archive_root / "manifest.json"
    manifest_document = json.loads(manifest_path.read_bytes())
    manifest_document["selected_inventory_sha256"] = hashlib.sha256(
        inventory_bytes
    ).hexdigest()
    manifest_bytes = json.dumps(manifest_document).encode()
    manifest_path.write_bytes(manifest_bytes)
    response_bytes = (
        altered_raw / "neotoma_selected_request_responses.json"
    ).read_bytes()
    new_receipt = build_request_receipt(
        inventory_bytes, manifest_bytes, response_bytes, rows
    )
    (altered_raw / "neotoma_selected_download_dispositions.json").write_text(
        json.dumps(new_receipt)
    )
    altered_rows, altered_source = load_validated_neotoma_raw_archive(archive_root)
    altered_snapshot = build_neotoma_relational_snapshot(
        altered_rows,
        source_snapshot_id=altered_source,
        build_id="unresolved-fixture",
        country_by_site_id=decisions,
    )
    altered_normalized = tmp_path / "unresolved-normalized"
    materialize_neotoma_relational_snapshot(
        altered_normalized, altered_snapshot, rows_per_part=3
    )
    altered_evidence = read_neotoma_evidence(archive_root, altered_normalized)
    unresolved = assess_neotoma_pollen_screen(altered_evidence).as_dict()[
        "selected_source_owner_evidence"
    ]
    assert unresolved["selected_datasets"] is None
    assert unresolved["identified_selected_datasets"] == 2
    assert unresolved["unresolved_inventory_occurrences"] == 1
    assert (
        "dataset_count_for_unresolved_inventory_occurrences"
        in unresolved["claims_not_made"]
    )
    altered_audit = audit_neotoma_roundtrip(archive_root, altered_normalized)
    assert altered_audit["status"] == "refused"
    assert altered_audit["selected_owner_correspondence"]["selected_datasets"] is None


def test_collector_and_raw_reader_support_outer_only_legacy_dataset(
    tmp_path, monkeypatch
):
    import json

    from bijux_pollenomics.collection.sources.neotoma import collection
    from bijux_pollenomics.collection.sources.neotoma.production import (
        load_validated_neotoma_raw_archive,
    )
    from tests.support.neotoma import country_boundaries

    row = _download()
    row["site"]["dataset"] = row["site"]["collectionunit"].pop("dataset")
    monkeypatch.setattr(
        collection, "fetch_neotoma_dataset_inventory_rows", lambda bbox: [_inventory()]
    )
    monkeypatch.setattr(
        collection, "filter_neotoma_dataset_inventory_rows", lambda rows, **kwargs: rows
    )
    monkeypatch.setattr(
        collection, "fetch_neotoma_dataset_response_batches", lambda ids: {201: [row]}
    )
    out = tmp_path / "neotoma"
    collection.collect_neotoma_data(out, country_boundaries(), (0, 0, 5, 5))
    raw = out / "raw"
    receipt = json.loads(
        (raw / "neotoma_selected_download_dispositions.json").read_bytes()
    )
    assert receipt["accepted_dataset_count"] == receipt["archived_dataset_count"] == 1
    assert (
        receipt["dispositions"][0]["reason"]
        == "selected_owner_matches_legacy_outer_only"
    )
    rows, source_id = load_validated_neotoma_raw_archive(
        raw / "neotoma_pollen_dataset_downloads"
    )
    assert rows == [row]

    from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
        assess_neotoma_pollen_screen,
    )
    from bijux_pollenomics.analysis.lra.materialization.reading import (
        read_neotoma_evidence,
    )
    from bijux_pollenomics.collection.sources.neotoma.country.decisions import (
        build_neotoma_site_country_decisions,
    )
    from bijux_pollenomics.collection.sources.neotoma.materialization import (
        materialize_neotoma_relational_snapshot,
    )
    from bijux_pollenomics.collection.sources.neotoma.relational import (
        build_neotoma_relational_snapshot,
    )
    from bijux_pollenomics.collection.sources.neotoma.roundtrip import (
        audit_neotoma_roundtrip,
    )

    decisions = build_neotoma_site_country_decisions(
        rows,
        country_boundaries(),
        boundary_artifact_digest="sha256:fixture",
        boundary_version="fixture",
    )
    snapshot = build_neotoma_relational_snapshot(
        rows,
        source_snapshot_id=source_id,
        build_id="fixture",
        country_by_site_id=decisions,
    )
    normalized = tmp_path / "normalized"
    materialize_neotoma_relational_snapshot(normalized, snapshot, rows_per_part=3)
    evidence = read_neotoma_evidence(
        raw / "neotoma_pollen_dataset_downloads", normalized
    )
    screen = assess_neotoma_pollen_screen(evidence).as_dict()
    assert screen["selected_source_owner_evidence"]["accepted_datasets"] == 1
    assert (
        screen["selected_source_owner_evidence"]["datasets_without_materialized_source"]
        == 0
    )
    assert all(
        "selected_source_owner_not_accepted" not in item["reason_codes"]
        for item in screen["sample_decisions"]
    )
    assert (
        audit_neotoma_roundtrip(raw / "neotoma_pollen_dataset_downloads", normalized)[
            "status"
        ]
        == "complete"
    )


def test_live_site_summary_does_not_admit_owner_mismatch(monkeypatch):
    from bijux_pollenomics.collection.sources.neotoma import collection

    inventory = [_inventory()]
    changed = _download(site_id=21)
    monkeypatch.setattr(
        collection, "fetch_neotoma_dataset_inventory_rows", lambda bbox: inventory
    )
    monkeypatch.setattr(
        collection, "filter_neotoma_dataset_inventory_rows", lambda rows, **kwargs: rows
    )
    monkeypatch.setattr(
        collection,
        "fetch_neotoma_dataset_response_batches",
        lambda ids: {201: [changed]},
    )
    with pytest.raises(ValueError, match="unresolved selected source owners"):
        collection.fetch_neotoma_pollen_rows((0, 0, 5, 5), {})


@pytest.mark.parametrize("shared_unit", [False, True])
def test_compact_lineage_excludes_quarantined_owners_at_shared_and_whole_sites(
    tmp_path, monkeypatch, shared_unit
):
    from collections import Counter
    import json

    from bijux_pollenomics.collection.sources.neotoma import collection
    from bijux_pollenomics.collection.sources.neotoma.country.decisions import (
        build_neotoma_site_country_decisions,
    )
    from bijux_pollenomics.collection.sources.neotoma.lineage import (
        build_neotoma_compact_lineage,
    )
    from bijux_pollenomics.collection.sources.neotoma.materialization import (
        materialize_neotoma_relational_snapshot,
    )
    from bijux_pollenomics.collection.sources.neotoma.production import (
        load_validated_neotoma_raw_archive,
    )
    from bijux_pollenomics.collection.sources.neotoma.relational import (
        build_neotoma_relational_snapshot,
    )
    from tests.support.neotoma import country_boundaries

    accepted_unit = 301 if shared_unit else 302
    inventory = [
        _inventory(201, 20, 301),
        _inventory(202, 20, accepted_unit),
        _inventory(203, 30, 303),
        _inventory(204, 40, 304),
    ]
    batches = {
        201: [_download(201, 20, 301)],
        202: [_download(202, 20, accepted_unit)],
        203: [_download(203, 30, 303)],
        204: [_download(204, 40, 304)],
    }
    del batches[204][0]["site"]["collectionunit"]["dataset"]["samples"][0]["datum"][0][
        "value"
    ]
    accepted_samples = batches[202][0]["site"]["collectionunit"]["dataset"]["samples"]
    accepted_samples[0]["datum"].append(deepcopy(accepted_samples[0]["datum"][0]))
    empty_sample = deepcopy(accepted_samples[0])
    empty_sample["sampleid"] = 1
    empty_sample["datum"] = []
    accepted_samples.insert(0, empty_sample)
    for identity in (201, 203):
        batches[identity][0]["site"]["dataset"]["database"] = "other"
    monkeypatch.setattr(
        collection, "fetch_neotoma_dataset_inventory_rows", lambda bbox: inventory
    )
    monkeypatch.setattr(
        collection, "filter_neotoma_dataset_inventory_rows", lambda rows, **kwargs: rows
    )
    monkeypatch.setattr(
        collection, "fetch_neotoma_dataset_response_batches", lambda ids: batches
    )
    output = tmp_path / "neotoma"
    collection_report = collection.collect_neotoma_data(
        output, country_boundaries(), (0, 0, 5, 5)
    )
    raw = output / "raw/neotoma_pollen_dataset_downloads"
    rows, source_id = load_validated_neotoma_raw_archive(raw)
    decisions = build_neotoma_site_country_decisions(
        rows,
        country_boundaries(),
        boundary_artifact_digest="sha256:fixture",
        boundary_version="fixture",
    )
    snapshot = build_neotoma_relational_snapshot(
        rows,
        source_snapshot_id=source_id,
        build_id="fixture",
        country_by_site_id=decisions,
    )
    normalized = tmp_path / "relational"
    materialize_neotoma_relational_snapshot(normalized, snapshot, rows_per_part=3)
    from bijux_pollenomics.collection.sources.neotoma import (
        read_compact_source_evidence,
    )
    from bijux_pollenomics.collection.sources.neotoma.compact_source import (
        validate_compact_source,
    )

    assert validate_compact_source(collection_report.raw_path, raw) == source_id
    detail = read_compact_source_evidence(collection_report.raw_path, raw, normalized)
    assert {row.payload()["dataset_id"] for row in detail.rows("datasets")} == {
        "neotoma:dataset:202",
        "neotoma:dataset:204",
    }
    observations = [row.payload() for row in detail.rows("observations")]
    assert {row["dataset_id"] for row in observations} == {
        "neotoma:dataset:202",
        "neotoma:dataset:204",
    }
    assert Counter(
        (
            row["dataset_id"],
            row["sample_id"],
            row["source_payload"]["taxonid"],
            "value" in row["source_payload"],
            row["source_payload"].get("value"),
        )
        for row in observations
    ) == Counter(
        {
            ("neotoma:dataset:202", "neotoma:sample:9203", 1947, True, 0): 2,
            ("neotoma:dataset:202", "neotoma:sample:9203", 8000, True, 12.5): 1,
            ("neotoma:dataset:204", "neotoma:sample:9205", 1947, False, None): 1,
            ("neotoma:dataset:204", "neotoma:sample:9205", 8000, True, 12.5): 1,
        }
    )
    assert len({row["observation_id"] for row in observations}) == len(observations)
    altered = json.loads(collection_report.raw_path.read_text())
    altered["rows"][0]["siteid"] = float(altered["rows"][0]["siteid"])
    altered_path = tmp_path / "altered-compact.json"
    altered_path.write_text(json.dumps(altered))
    with pytest.raises(ValueError, match="compact inventory differs"):
        validate_compact_source(altered_path, raw)
    altered = json.loads(collection_report.raw_path.read_text())
    altered["rows"][0]["siteid"] = 999
    altered_path = tmp_path / "altered-compact.json"
    altered_path.write_text(json.dumps(altered))
    with pytest.raises(ValueError, match="compact inventory differs"):
        validate_compact_source(altered_path, raw)
    del altered["source_authority"]
    altered_path.write_text(json.dumps(altered))
    with pytest.raises(ValueError, match="source authority is unavailable"):
        validate_compact_source(altered_path, raw)
    with pytest.raises((OSError, ValueError)):
        validate_compact_source(collection_report.raw_path, tmp_path / "missing")
    monkeypatch.setattr(
        collection, "load_repository_country_boundaries", lambda _: country_boundaries()
    )
    original_geojson = collection_report.normalized_geojson_path.read_bytes()
    refreshed = collection.materialize_neotoma_repository_surfaces(tmp_path)
    assert refreshed.raw_path == collection_report.raw_path
    collection_report.normalized_geojson_path.write_bytes(original_geojson)
    original_compact = collection_report.raw_path.read_bytes()
    from bijux_pollenomics.collection.sources.neotoma import compact_source

    tampered = json.loads(original_compact)
    tampered["rows"][0]["siteid"] = 999
    collection_report.raw_path.write_text(json.dumps(tampered))
    original_validator = compact_source.validate_compact_source

    def swap_before_validation(path, archive, **kwargs):
        collection_report.raw_path.write_bytes(original_compact)
        return original_validator(path, archive, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(compact_source, "validate_compact_source", swap_before_validation)
        with pytest.raises(ValueError, match="changed before source validation"):
            collection.materialize_neotoma_repository_surfaces(tmp_path)
        collection_report.raw_path.write_text(json.dumps(tampered))
        with pytest.raises(ValueError, match="changed before source validation"):
            read_compact_source_evidence(collection_report.raw_path, raw, normalized)
    collection_report.raw_path.write_bytes(original_compact)
    original_normalize = collection.normalize_neotoma_rows

    def change_before_publication(*args, **kwargs):
        records = original_normalize(*args, **kwargs)
        collection_report.raw_path.write_text(json.dumps(tampered))
        return records

    with monkeypatch.context() as patch:
        patch.setattr(collection, "normalize_neotoma_rows", change_before_publication)
        with pytest.raises(ValueError, match="changed before publication"):
            collection.materialize_neotoma_repository_surfaces(tmp_path)
    collection_report.raw_path.write_bytes(original_compact)
    stripped = json.loads(original_compact)
    del stripped["source_authority"]
    collection_report.raw_path.write_text(json.dumps(stripped))
    with pytest.raises(ValueError, match="compact source authority is unavailable"):
        collection.materialize_neotoma_repository_surfaces(tmp_path)
    with pytest.raises(ValueError, match="compact inventory changed"):
        list(detail.rows("samples"))
    manifest_path = raw / "manifest.json"
    original_manifest = manifest_path.read_bytes()
    manifest_path.unlink()
    try:
        with pytest.raises(ValueError, match="compact source authority is unavailable"):
            collection.materialize_neotoma_repository_surfaces(tmp_path)
        del stripped["schema_version"]
        stripped["rows"][0]["siteid"] = 999
        collection_report.raw_path.write_text(json.dumps(stripped))
        with pytest.raises(ValueError, match="requires its pinned SHA-256"):
            collection.materialize_neotoma_repository_surfaces(tmp_path)
        with pytest.raises(ValueError, match="requires its pinned SHA-256"):
            collection.materialize_neotoma_repository_surfaces(
                tmp_path, legacy_snapshot_sha256="0" * 64
            )
        collection_report.raw_path.write_bytes(original_compact)
        with pytest.raises((OSError, ValueError)):
            collection.materialize_neotoma_repository_surfaces(tmp_path)
    finally:
        manifest_path.write_bytes(original_manifest)
        collection_report.raw_path.write_bytes(original_compact)
    lineage = build_neotoma_compact_lineage(
        compact_geojson_path=collection_report.normalized_geojson_path,
        relational_root=normalized,
        raw_archive_root=raw,
    )
    assert lineage["status"] == "complete"
    owner_input = lineage["input_artifacts"]["selected_source_owner"]
    assert owner_input["original_acquisition_custody"] == "not_asserted"
    assert owner_input["source_snapshot_id"] == source_id
    assert {item["path"].rsplit("/", 1)[-1] for item in owner_input["files"]} == {
        "neotoma_pollen_dataset_inventory.json",
        "neotoma_selected_download_dispositions.json",
        "neotoma_selected_request_responses.json",
    }
    forward = {
        row["relational_site_id"]: row for row in lineage["compact_to_relational"]
    }
    shared = forward["neotoma:site:20"]
    assert shared["site_owner_scope"] == "mixed"
    assert shared["relational_site_locator"] is None
    assert shared["relational_detail_query"] is None
    assert shared["detail_row_counts"]["collection_units"] == (0 if shared_unit else 1)
    assert (
        shared["sample_evidence_locator"]["parent_identities"]["dataset_id"]
        == "neotoma:dataset:202"
    )
    assert shared["sample_evidence_locator"]["identity_value"] == "neotoma:sample:9203"
    assert (
        shared["observation_evidence_locator"]["parent_identities"]["dataset_id"]
        == "neotoma:dataset:202"
    )
    assert forward["neotoma:site:40"]["relational_site_locator"] is not None
    reverse = {
        row["relational_site_id"]: row for row in lineage["relational_to_compact"]
    }
    assert (
        reverse["neotoma:site:30"]["compact_publication_reason_code"]
        == "selected_source_owner_quarantined"
    )
    assert reverse["neotoma:site:30"]["relational_site_locator"] is None
    assert lineage["summary"]["selected_owner_exclusion_count"] == 1
    import json

    from bijux_pollenomics.collection.sources.neotoma.refresh_review import (
        build_neotoma_refresh_baseline,
    )

    lineage_path = tmp_path / "lineage.json"
    lineage_path.write_text(json.dumps(lineage))
    baseline = build_neotoma_refresh_baseline(
        raw_archive_root=raw,
        relational_root=normalized,
        compact_geojson_path=collection_report.normalized_geojson_path,
        lineage_path=lineage_path,
    )
    assert baseline["identity"]["source_snapshot_id"] == source_id
    forged = deepcopy(lineage)
    forged_shared = next(
        row
        for row in forged["compact_to_relational"]
        if row["relational_site_id"] == "neotoma:site:20"
    )
    forged_shared["sample_evidence_locator"]["parent_identities"]["dataset_id"] = (
        "neotoma:dataset:201"
    )
    lineage_path.write_text(json.dumps(forged))
    with pytest.raises(
        ValueError, match="lineage differs from selected source authority"
    ):
        build_neotoma_refresh_baseline(
            raw_archive_root=raw,
            relational_root=normalized,
            compact_geojson_path=collection_report.normalized_geojson_path,
            lineage_path=lineage_path,
        )

    stripped = deepcopy(lineage)
    del stripped["input_artifacts"]["selected_source_owner"]
    lineage_path.write_text(json.dumps(stripped))
    with pytest.raises(ValueError, match="lineage selected source owner"):
        build_neotoma_refresh_baseline(
            raw_archive_root=raw,
            relational_root=normalized,
            compact_geojson_path=collection_report.normalized_geojson_path,
            lineage_path=lineage_path,
        )

    missing = build_neotoma_compact_lineage(
        compact_geojson_path=collection_report.normalized_geojson_path,
        relational_root=normalized,
    )
    assert missing["status"] == "refused"
    assert missing["refusal_reasons"] == ["missing_selected_source_owner_authority"]
    assert missing["compact_to_relational"] == []
    inventory_path = raw.parent / "neotoma_pollen_dataset_inventory.json"
    inventory_path.write_bytes(inventory_path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Source authority changed"):
        list(detail.rows("observations"))
    with pytest.raises(ValueError):
        validate_compact_source(collection_report.raw_path, raw)
    stale = build_neotoma_compact_lineage(
        compact_geojson_path=collection_report.normalized_geojson_path,
        relational_root=normalized,
        raw_archive_root=raw,
    )
    assert stale["status"] == "refused"
    assert stale["refusal_reasons"] == ["unverified_selected_source_owner_authority"]
    assert stale["compact_to_relational"] == []


@pytest.mark.parametrize("reverse", [False, True])
def test_live_site_summary_refuses_sample_reused_under_another_owner(
    monkeypatch, reverse
):
    from bijux_pollenomics.collection.sources.neotoma import collection

    inventory = [_inventory(), _inventory(202, 21, 302)]
    first, second = _download(), _download(202, 21, 302)
    first_samples = first["site"]["collectionunit"]["dataset"]["samples"]
    second_samples = second["site"]["collectionunit"]["dataset"]["samples"]
    second_samples[0]["sampleid"] = first_samples[0]["sampleid"]
    if reverse:
        inventory.reverse()
    monkeypatch.setattr(
        collection, "fetch_neotoma_dataset_inventory_rows", lambda bbox: inventory
    )
    monkeypatch.setattr(
        collection, "filter_neotoma_dataset_inventory_rows", lambda rows, **kwargs: rows
    )
    monkeypatch.setattr(
        collection,
        "fetch_neotoma_dataset_response_batches",
        lambda ids: {201: [first], 202: [second]},
    )
    with pytest.raises(ValueError, match="conflicting dataset owners"):
        collection.fetch_neotoma_pollen_rows((0, 0, 5, 5), {})


@pytest.mark.parametrize("reverse", [False, True])
def test_live_summary_retains_occurrence_owners_and_value_presence(
    monkeypatch, reverse
):
    from bijux_pollenomics.collection.sources.neotoma import collection

    inventory = [_inventory(), _inventory(202, 21, 302)]
    first, second = _download(), _download(202, 21, 302)
    for row in (first, second):
        data = row["site"]["collectionunit"]["dataset"]["samples"][0]["datum"]
        del data[1]
    del second["site"]["collectionunit"]["dataset"]["samples"][0]["datum"][0]["value"]
    if reverse:
        inventory.reverse()
    monkeypatch.setattr(
        collection, "fetch_neotoma_dataset_inventory_rows", lambda bbox: inventory
    )
    monkeypatch.setattr(
        collection, "filter_neotoma_dataset_inventory_rows", lambda rows, **kwargs: rows
    )
    monkeypatch.setattr(
        collection,
        "fetch_neotoma_dataset_response_batches",
        lambda ids: {201: [first], 202: [second]},
    )
    rows = collection.fetch_neotoma_pollen_rows((0, 0, 5, 5), {})
    actual = []
    for site in rows:
        for unit in site["collectionunits"]:
            for dataset in unit["datasets"]:
                for sample in dataset["samples"]:
                    for datum in sample["datum"]:
                        actual.append(
                            (
                                site["siteid"],
                                unit["collectionunitid"],
                                dataset["datasetid"],
                                sample["sampleid"],
                                datum["taxonid"],
                                "value" in datum,
                                datum.get("value"),
                            )
                        )
    assert sorted(actual) == [
        (20, 301, 201, 9202, 1947, True, 0),
        (21, 302, 202, 9203, 1947, False, None),
    ]
