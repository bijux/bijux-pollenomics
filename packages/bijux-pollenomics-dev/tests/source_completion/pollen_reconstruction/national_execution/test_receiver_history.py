"""Read exact retained receiver alternatives through the national and private routes."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import stat
from typing import Any
from xml.etree import ElementTree

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.assessments import (
    assess_requests,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.execution import (
    ObservationBatch,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.product_requests import (
    receiver_preflight,
    receiver_preflight_document,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.receiver_history import (
    publish_receiver_history,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.receiver_inventory import (
    SOURCE_DESCRIPTOR,
    SOURCE_ID,
    load_receiver_inventory,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.release_products import (
    _validate_receiver_preflight,
    read_release,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.scenarios import (
    chronology_scenarios,
)

from .test_product_requests import frame


def _pin(archive: Path, name: str, content: dict[str, Any]) -> dict[str, Any]:
    payload = json.dumps(content, sort_keys=True).encode()
    digest = sha256(payload).hexdigest()
    path = archive / "objects" / digest[:2] / digest
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return {"path": name, "sha256": digest, "size": len(payload)}


def _fixture(root: Path, *, two_owners: bool = False) -> tuple[Path, Path, str]:
    repository = root / "checkout"
    descriptor = repository / SOURCE_DESCRIPTOR
    descriptor.parent.mkdir(parents=True)
    (repository / "artifacts").mkdir()
    archive = root / "private-archive"
    workbook = {
        "historical_identity_authenticated": False,
        "positive_static_radius_available": True,
        "metadata_site_type": "lake",
        "publication_row": 1,
        "metadata_site_name": "Recorded basin",
        "metadata_radius_m": 239,
        "metadata_radius_source_literal": "239",
        "metadata_code": "TEST",
        "metadata_restriction_flag": "R",
        "metadata_top_BP": "-40.5",
        "metadata_bottom_BP": "2200",
    }
    first = {
        "historical_identity_admitted": False,
        "source_profile_key": "literal-control",
        "native_site_id": 1,
        "native_collection_unit_id": 10,
        "native_dataset_id": 100,
        "native_chronology_id": 7,
        "static_radius_m": 239,
        "source_site_name": "Recorded basin",
        "all_original_geometry_protocol_candidates": [workbook],
    }
    profiles = [first]
    if two_owners:
        profiles.append(
            {
                **first,
                "source_profile_key": "second-literal-control",
                "native_site_id": 2,
                "native_collection_unit_id": 20,
                "native_dataset_id": 200,
                "native_chronology_id": 8,
                "source_site_name": "Second basin",
                "all_original_geometry_protocol_candidates": [
                    {
                        **workbook,
                        "publication_row": 2,
                        "metadata_site_name": "Second basin",
                    }
                ],
            }
        )
    protocol = _pin(
        archive,
        "protocol.json",
        {
            "kind": "source-observed-literal-panel-physical-extension",
            "profiles_by_dataset_chronology_radius": profiles,
        },
    )
    schema = "snapshot.v1"
    manifest = _pin(
        archive,
        "manifest.json",
        {
            "schema_version": schema,
            "file_count": 1,
            "files": {"protocol.json": protocol["sha256"]},
        },
    )
    descriptor.write_text(
        json.dumps(
            {
                "schema_version": "qualified-author-snapshot.v1",
                "source_id": SOURCE_ID,
                "snapshot_schema_version": schema,
                "file_count": 1,
                "manifest": manifest,
                "files": [protocol],
            }
        ),
        encoding="utf-8",
    )
    return repository, archive, str(protocol["sha256"])


def test_private_peers_preserve_source_dates_without_adding_validity(
    tmp_path: Path,
) -> None:
    parquet = pytest.importorskip("pyarrow.parquet")
    repository, archive, source_sha = _fixture(tmp_path)
    destination = repository / "artifacts/receiver-history"
    pin = publish_receiver_history(repository, archive, destination)
    manifest = (destination / "geometry-manifest.json").read_bytes()
    assert sha256(manifest).hexdigest() == pin
    payload = json.loads(manifest)
    assert payload["geometry_eligible_association_count"] == 0
    assert payload["geometry_excluded_association_count"] == 1
    assert payload["source_protocol_sha256"] == source_sha
    for name, digest in payload["products"].items():
        path = destination / name
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert sha256(path.read_bytes()).hexdigest() == digest
    (row,) = parquet.read_table(destination / "basin-history.parquet").to_pylist()
    assert row["reported_static_radius_m"] == 239
    assert row["source_chronology_top_reported_bp"] == "-40.5"
    assert row["source_chronology_bottom_reported_bp"] == "2200"
    assert row["geometry_valid_from_cal_bp"] is None
    assert row["geometry_valid_to_cal_bp_exclusive"] is None
    assert row["fit_radius_m"] is None
    assert row["owner_status"] == "physical_receiver_identity_unverified"
    svg = ElementTree.parse(destination / "radius-timeline.svg")
    assert "Validity unavailable" in set(svg.getroot().itertext())
    with pytest.raises(ReportRebuildError, match="absent"):
        publish_receiver_history(repository, archive, destination)


def test_changed_protocol_bytes_cannot_grant_historical_geometry(
    tmp_path: Path,
) -> None:
    repository, archive, source_sha = _fixture(tmp_path)
    current = archive / "objects" / source_sha[:2] / source_sha
    data = current.read_text(encoding="utf-8")
    current.write_text(data.replace("false", "true "), encoding="utf-8")
    with pytest.raises(ValueError, match="differs from its registered bytes"):
        load_receiver_inventory(repository, archive)


def test_national_preflight_preserves_observation_and_protected_request_scopes(
    tmp_path: Path,
) -> None:
    repository, archive, digest = _fixture(tmp_path)
    inventory = load_receiver_inventory(repository, archive)
    prepared = frame()
    geometry = receiver_preflight(prepared.frame, inventory)
    outcomes, complete = assess_requests(
        prepared,
        chronology_scenarios(prepared),
        ObservationBatch((), (), (), 0, 0),
        geometry=geometry,
    )
    protected = [
        row for row in outcomes if row["method"] in {"regional_reveals", "local_love"}
    ]
    assert protected and complete["actual_regional_local_fits"] == 0
    for row in protected:
        assert row["execution"] == "not_attempted"
        assert (
            "physical_receiver_identity_unverified" in row["secondary_reasons"]
        ) == row["entity_id"].endswith("/dataset:100")
    assert all(
        "physical_receiver_identity_unverified" not in row["secondary_reasons"]
        for row in outcomes
        if row["method"] == "observed_window_profile"
    )
    report = receiver_preflight_document(geometry, inventory)
    assert report["source_protocol_sha256"] == digest
    _validate_receiver_preflight(outcomes, report, inventory)
    without_geometry, _ = assess_requests(
        prepared,
        chronology_scenarios(prepared),
        ObservationBatch((), (), (), 0, 0),
    )
    assert all(
        "no_geometry_evidence" in row["secondary_reasons"]
        and row["execution"] == "not_attempted"
        for row in without_geometry
        if row["method"] in {"regional_reveals", "local_love"}
    )
    tampered = deepcopy(outcomes)
    for row in tampered:
        if "physical_receiver_identity_unverified" in row["secondary_reasons"]:
            row["secondary_reasons"].remove("physical_receiver_identity_unverified")
            break
    with pytest.raises(ValueError, match="disagrees with request outcomes"):
        _validate_receiver_preflight(tampered, report, inventory)


@pytest.mark.parametrize("mutation", ["same_status_swap", "unrelated_digest"])
def test_resealed_receiver_source_claim_must_match_external_archive(
    tmp_path: Path, mutation: str
) -> None:
    from .test_release_products import publish

    repository, archive, _ = _fixture(tmp_path, two_owners=True)
    output, issued = publish(repository, receiver_archive=archive)
    with pytest.raises(ValueError, match="requires its authorized source archive"):
        read_release(output, trusted_manifest_sha256=issued["manifest_sha256"])
    assert read_release(
        output,
        trusted_manifest_sha256=issued["manifest_sha256"],
        repository=repository,
        receiver_archive=archive,
    )["all_peer_hashes_verified"]
    manifest_path = output / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    name = "receiver-geometry-preflight.json"
    peer = output / name
    report = json.loads(peer.read_bytes())
    first, second = report["dataset_assessments"].values()
    assert (
        first[0]["status"]
        == second[0]["status"]
        == "physical_receiver_identity_unverified"
    )
    assert [first[0]["evidence_ids"], second[0]["evidence_ids"]] == [
        ["workbook-row:1"],
        ["workbook-row:2"],
    ]
    if mutation == "same_status_swap":
        first[0]["evidence_ids"], second[0]["evidence_ids"] = (
            second[0]["evidence_ids"],
            first[0]["evidence_ids"],
        )
    else:
        report["source_protocol_sha256"] = "0" * 64
    changed = json.dumps(report, sort_keys=True).encode()
    peer.write_bytes(changed)
    manifest["product_sha256"][name] = sha256(changed).hexdigest()
    resealed = json.dumps(manifest, sort_keys=True).encode()
    manifest_path.write_bytes(resealed)
    with pytest.raises(
        ValueError, match="differs from its authenticated source projection"
    ):
        read_release(
            output,
            trusted_manifest_sha256=sha256(resealed).hexdigest(),
            repository=repository,
            receiver_archive=archive,
        )
