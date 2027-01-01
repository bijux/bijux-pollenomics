"""Point chronology must not be presented as a source interval."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution.service import run_lra_request
from bijux_pollenomics.analysis.lra.inputs.validation import validate_request
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics.reporting.lra_products.contracts import LRAPresentationRefusal
from bijux_pollenomics.reporting.lra_products.workflow import render_lra_report

from ..support import request_fixture


def point_request(root: Path) -> dict[str, Any]:
    request = request_fixture(root)
    request["schema_version"] = "lra-point-reveals-request.v1"
    sample = request["regional"]["samples"][0]
    del sample["age_support_bp"]
    sample["age_points_bp"] = [5410, 5590]
    sample["age_bounds_status"] = "not_reported"
    return request


def test_point_request_reaches_product_reader_without_invented_intervals(
    tmp_path: Path,
) -> None:
    request = point_request(tmp_path)
    product = run_lra_request(
        request, input_root=tmp_path, destination=tmp_path / "product"
    )
    verified = read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    manifest = verified.manifest()
    assert (
        manifest["units"]["age_support"]
        == "typed BP point estimates; bounds not reported; present=1950 CE"
    )
    assert manifest["scientific_acceptance"] == "not_evaluated"
    assert (
        manifest["chronology_posture"]
        == "conditional_point_membership_bounds_not_reported"
    )
    saved = json.loads((product.directory / "request.json").read_text())
    sample = saved["regional"]["samples"][0]
    assert sample["age_points_bp"] == [5410, 5590]
    assert sample["age_bounds_status"] == "not_reported"
    assert "age_support_bp" not in sample

    geometry = tmp_path / "geometry.json"
    geometry.write_text("{}")
    with pytest.raises(LRAPresentationRefusal) as error:
        render_lra_report(
            product.directory,
            expected_manifest_sha256=product.manifest_sha256,
            geometry_path=geometry,
            expected_geometry_sha256=hashlib.sha256(geometry.read_bytes()).hexdigest(),
            destination=tmp_path / "presentation",
        )
    assert error.value.reason_code == "invalid_lra_presentation"
    assert not (tmp_path / "presentation").exists()


@pytest.mark.parametrize("points", [[5399], [5600], [5601], [], [float("nan")]])
def test_point_request_refuses_missing_invalid_or_outside_bin(
    tmp_path: Path, points: list[float]
) -> None:
    request = point_request(tmp_path)
    request["regional"]["samples"][0]["age_points_bp"] = points
    with pytest.raises(LRARefusal):
        validate_request(request, input_root=tmp_path)


def test_point_request_cannot_claim_observed_bounds(tmp_path: Path) -> None:
    request = point_request(tmp_path)
    request["regional"]["samples"][0]["age_support_bp"] = [[5410, 5410]]
    with pytest.raises(LRARefusal):
        validate_request(request, input_root=tmp_path)


def test_point_request_cannot_be_used_as_paired_uncertainty_support(
    tmp_path: Path,
) -> None:
    request = point_request(tmp_path)
    request["operation"] = "lra"
    with pytest.raises(LRARefusal):
        validate_request(request, input_root=tmp_path)


def source_request(root: Path) -> dict[str, Any]:
    request = point_request(root)
    request["data_kind"] = "source_observations"
    request["regional"]["samples"][0]["site_id"] = "7"
    request["regional"]["samples"][0]["age_type"] = "calibrated_bp"
    request["regional"]["samples"][0]["counts"] = [60, 40]
    request["regional"]["samples"][0]["native_source"] = {
        "provider": "neotoma",
        "dataset_id": 9,
        "collection_unit_id": 8,
        "chronology_id": 10,
        "sample_ids": [11, 12],
        "taxon_ids": [1, 2],
        "full_pollen_nisp": 120,
    }
    rows = []
    for identity, age, counts in [(11, 5410, [30, 20]), (12, 5590, [30, 20])]:
        rows.append(
            {
                "sampleid": identity,
                "ages": [
                    {
                        "chronologyid": 10,
                        "age": age,
                        "agetype": "Calibrated radiocarbon years BP",
                        "ageyounger": None,
                        "ageolder": None,
                    }
                ],
                "datum": [
                    {
                        "taxonid": taxon,
                        "variablename": name,
                        "element": "pollen",
                        "units": "NISP",
                        "value": count,
                    }
                    for taxon, name, count in [
                        (1, "Alnus", counts[0]),
                        (2, "Betula", counts[1]),
                        (3, "Other", 10),
                    ]
                ],
            }
        )
    source = {
        "rows": [
            {
                "site": {
                    "siteid": 7,
                    "dataset": {"datasetid": 9},
                    "collectionunit": {
                        "collectionunitid": 8,
                        "chronologies": [
                            {
                                "chronology": {
                                    "chronologyid": 10,
                                    "chronology": {
                                        "modelagetype": "Calibrated radiocarbon years BP"
                                    },
                                }
                            }
                        ],
                        "dataset": {"datasetid": 9, "samples": rows},
                    },
                }
            }
        ]
    }
    raw = json.dumps(source).encode()
    (root / "raw_snapshot.txt").write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    return request


def test_source_point_membership_binds_native_ages_counts_and_denominator(
    tmp_path: Path,
) -> None:
    request = source_request(tmp_path)
    assert validate_request(request, input_root=tmp_path).payload() == request
    sample = request["regional"]["samples"][0]
    sample["age_points_bp"][0] = 5411
    with pytest.raises(LRARefusal):
        validate_request(request, input_root=tmp_path)


def test_source_point_refuses_boolean_taxon_identity(tmp_path: Path) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    source = json.loads(path.read_text())
    source["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][0]["datum"][0][
        "taxonid"
    ] = True
    raw = json.dumps(source).encode()
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    with pytest.raises(LRARefusal, match="taxon"):
        validate_request(request, input_root=tmp_path)


@pytest.mark.parametrize("invalid_id", [True, 1.0])
def test_invalid_dataset_row_is_rejected_before_dataset_join(
    tmp_path: Path, invalid_id: object
) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    source = json.loads(path.read_text())
    site = source["rows"][0]["site"]
    site["dataset"]["datasetid"] = 1
    site["collectionunit"]["dataset"]["datasetid"] = 1
    request["regional"]["samples"][0]["native_source"]["dataset_id"] = 1
    extra = json.loads(json.dumps(source["rows"][0]))
    extra["site"]["dataset"]["datasetid"] = invalid_id
    source["rows"].append(extra)
    raw = json.dumps(source).encode()
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    with pytest.raises(LRARefusal, match="identity must be a positive integer"):
        validate_request(request, input_root=tmp_path)


@pytest.mark.parametrize("invalid_id", [0, -1])
def test_out_of_window_sample_requires_valid_native_identity(
    tmp_path: Path, invalid_id: int
) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    source = json.loads(path.read_text())
    samples = source["rows"][0]["site"]["collectionunit"]["dataset"]["samples"]
    extra = json.loads(json.dumps(samples[0]))
    extra["sampleid"] = invalid_id
    extra["ages"][0]["age"] = 10000
    samples.append(extra)
    raw = json.dumps(source).encode()
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    with pytest.raises(LRARefusal, match="positive integer"):
        validate_request(request, input_root=tmp_path)


@pytest.mark.parametrize(
    "owner",
    ["site", "unit", "outer_dataset", "inner_dataset", "chronology", "sample_age"],
)
def test_source_point_refuses_boolean_owner_id(tmp_path: Path, owner: str) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    source = json.loads(path.read_text())
    site = source["rows"][0]["site"]
    unit = site["collectionunit"]
    native = request["regional"]["samples"][0]["native_source"]
    if owner == "site":
        request["regional"]["samples"][0]["site_id"] = "1"
        site["siteid"] = True
    elif owner == "unit":
        native["collection_unit_id"] = 1
        unit["collectionunitid"] = True
    elif owner in {"outer_dataset", "inner_dataset"}:
        native["dataset_id"] = 1
        site["dataset"]["datasetid"] = True if owner == "outer_dataset" else 1
        unit["dataset"]["datasetid"] = True if owner == "inner_dataset" else 1
    else:
        native["chronology_id"] = 1
        unit["chronologies"][0]["chronology"]["chronologyid"] = (
            True if owner == "chronology" else 1
        )
        for sample in unit["dataset"]["samples"]:
            sample["ages"][0]["chronologyid"] = True if owner == "sample_age" else 1
    raw = json.dumps(source).encode()
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    with pytest.raises(LRARefusal):
        validate_request(request, input_root=tmp_path)


@pytest.mark.parametrize(
    ("element", "elementtype"), [("pollen", "stomata"), ("stomata", "pollen")]
)
@pytest.mark.parametrize("datum_index", [0, 2])
def test_source_point_consumer_refuses_contradictory_pollen_element(
    tmp_path: Path, element: str, elementtype: str, datum_index: int
) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    source = json.loads(path.read_text())
    cell = source["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][0][
        "datum"
    ][datum_index]
    cell.update(element=element, elementtype=elementtype)
    raw = json.dumps(source).encode()
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    with pytest.raises(LRARefusal, match="pollen element"):
        run_lra_request(request, input_root=tmp_path, destination=tmp_path / "product")
    assert not (tmp_path / "product").exists()


def test_source_point_consumer_accepts_consistent_and_unreported_elements(
    tmp_path: Path,
) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    source = json.loads(path.read_text())
    cells = source["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][0][
        "datum"
    ]
    cells[0]["elementtype"] = "pollen"
    cells[1]["elementtype"] = None
    cells.append(
        {"element": "stomata", "elementtype": "stomata", "units": "NISP", "value": 100}
    )
    raw = json.dumps(source).encode()
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    product = run_lra_request(
        request, input_root=tmp_path, destination=tmp_path / "product"
    )
    result = read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    assert result.manifest()["native_full_pollen_nisp"] == 120


@pytest.mark.parametrize("datum_index", [0, 2])
@pytest.mark.parametrize("collision", ["same_identity", "same_id", "same_label"])
def test_source_point_consumer_refuses_ambiguous_pollen_denominator(
    tmp_path: Path, datum_index: int, collision: str
) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    source = json.loads(path.read_text())
    cells = source["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][0][
        "datum"
    ]
    duplicate = dict(cells[datum_index])
    if collision == "same_id":
        duplicate["variablename"] = "Conflicting name"
    elif collision == "same_label":
        duplicate["taxonid"] = 999
    cells.append(duplicate)
    sample = request["regional"]["samples"][0]
    sample["native_source"]["full_pollen_nisp"] += duplicate["value"]
    if datum_index == 0 and collision != "same_label":
        sample["counts"][0] += duplicate["value"]
    raw = json.dumps(source).encode()
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    with pytest.raises(LRARefusal, match="ambiguous native pollen"):
        run_lra_request(request, input_root=tmp_path, destination=tmp_path / "product")
    assert not (tmp_path / "product").exists()


def test_source_point_consumer_preserves_distinct_pollen_and_stomate_roles(
    tmp_path: Path,
) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    source = json.loads(path.read_text())
    cells = source["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][0][
        "datum"
    ]
    stomate = dict(cells[0])
    stomate.update(element="stomate", elementtype="stomate")
    cells.append(stomate)
    concentration = dict(cells[0])
    concentration["units"] = "grains/cm3"
    cells.append(concentration)
    raw = json.dumps(source).encode()
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    product = run_lra_request(
        request, input_root=tmp_path, destination=tmp_path / "product"
    )
    result = read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    assert result.manifest()["native_full_pollen_nisp"] == 120


def test_source_point_consumer_refuses_unresolved_retained_group_rows(
    tmp_path: Path,
) -> None:
    repository = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if repository is None:
        pytest.skip("retained public Neotoma source not selected")
    source = (
        Path(repository)
        / "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-005.json"
    )
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    shutil.copyfile(source, path)
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    assert digest == "93a673c6fa66522667be2292cda076489330cbe1b5da8cea6b000d9c124c10cc"
    request["evidence"][0]["sha256"] = digest
    data = json.loads(source.read_bytes())
    owners = next(
        row["site"]["collectionunit"]["dataset"]["samples"]
        for row in data["rows"]
        if row["site"]["dataset"]["datasetid"] == 20279
    )
    owner = next(row for row in owners if row["sampleid"] == 185340)
    matching = [row for row in owner["datum"] if row["taxonid"] == 27884]
    assert [(row["value"], row["ecologicalgroup"]) for row in matching] == [
        (1, "TRSH"),
        (1, "UNID"),
    ]
    sample = request["regional"]["samples"][0]
    sample.update(site_id="13476", age_points_bp=[6729], counts=[31, 139])
    sample["native_source"].update(
        dataset_id=20279,
        collection_unit_id=15098,
        chronology_id=11738,
        sample_ids=[185340],
        taxon_ids=[330, 29],
        full_pollen_nisp=593,
    )
    request["temporal_matching"]["bins"][0].update(younger_bp=6729, older_bp=6730)
    with pytest.raises(LRARefusal, match="ambiguous native pollen"):
        run_lra_request(request, input_root=tmp_path, destination=tmp_path / "product")
    assert not (tmp_path / "product").exists()


def test_native_product_distinguishes_pooled_row_from_source_owners(
    tmp_path: Path,
) -> None:
    request = source_request(tmp_path)
    product = run_lra_request(
        request, input_root=tmp_path, destination=tmp_path / "native-product"
    )
    manifest = read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    ).manifest()
    assert manifest["included_sample_count"] == 1
    assert manifest["native_source_sample_count"] == 2
    assert manifest["native_full_pollen_nisp"] == 120


def test_source_point_membership_preserves_reported_bounds(tmp_path: Path) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    source = json.loads(path.read_text())
    owners = source["rows"][0]["site"]["collectionunit"]["dataset"]["samples"]
    bounds = [[5300, 5500], [5500, 5700]]
    for owner, (younger, older) in zip(owners, bounds, strict=True):
        owner["ages"][0].update(ageyounger=younger, ageolder=older)
    raw = json.dumps(source).encode()
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    sample = request["regional"]["samples"][0]
    sample["age_bounds_status"] = "reported"
    sample["reported_age_bounds_bp"] = bounds
    product = run_lra_request(
        request, input_root=tmp_path, destination=tmp_path / "bounded"
    )
    manifest = read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    ).manifest()
    assert (
        manifest["chronology_posture"]
        == "conditional_point_membership_reported_bounds_not_propagated"
    )
    assert "not propagated" in manifest["units"]["age_support"]
    for altered in (None, [[5301, 5500], [5500, 5700]], [[5300, 5500]]):
        changed = json.loads(json.dumps(request))
        item = changed["regional"]["samples"][0]
        if altered is None:
            del item["reported_age_bounds_bp"]
        else:
            item["reported_age_bounds_bp"] = altered
        with pytest.raises(LRARefusal):
            validate_request(changed, input_root=tmp_path)
    source["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][0]["ages"][0][
        "ageyounger"
    ] = 5299
    changed_raw = json.dumps(source).encode()
    path.write_bytes(changed_raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(changed_raw).hexdigest()
    with pytest.raises(LRARefusal, match="reported age bounds differ"):
        validate_request(request, input_root=tmp_path)


def test_synthetic_request_cannot_claim_source_reported_bounds(tmp_path: Path) -> None:
    request = point_request(tmp_path)
    sample = request["regional"]["samples"][0]
    sample["age_bounds_status"] = "reported"
    sample["reported_age_bounds_bp"] = [[5300, 5500], [5500, 5700]]
    with pytest.raises(LRARefusal):
        validate_request(request, input_root=tmp_path)


def test_native_request_accepts_closed_bounds_at_both_endpoints(
    tmp_path: Path,
) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    source = json.loads(path.read_text())
    owners = source["rows"][0]["site"]["collectionunit"]["dataset"]["samples"]
    bounds = [[5410, 5500], [5500, 5590]]
    for owner, (younger, older) in zip(owners, bounds, strict=True):
        owner["ages"][0].update(ageyounger=younger, ageolder=older)
    raw = json.dumps(source).encode()
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    sample = request["regional"]["samples"][0]
    sample["age_bounds_status"] = "reported"
    sample["reported_age_bounds_bp"] = bounds
    validate_request(request, input_root=tmp_path)

    owners[0]["ages"][0].update(ageyounger=5411, ageolder=5500)
    sample["reported_age_bounds_bp"][0] = [5411, 5500]
    raw = json.dumps(source).encode()
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    with pytest.raises(LRARefusal):
        validate_request(request, input_root=tmp_path)


@pytest.mark.parametrize(
    ("field", "literal", "admitted"),
    [
        ("ageyounger", "5409.9999999999999", True),
        ("ageyounger", "5410.0", True),
        ("ageyounger", "5410.0000000000001", False),
        ("ageolder", "5409.9999999999999", False),
        ("ageolder", "5410.0", True),
        ("ageolder", "5410.0000000000001", True),
    ],
)
def test_native_exact_bounds_contain_source_point_before_narrowing(
    tmp_path: Path, field: str, literal: str, admitted: bool
) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    source = json.loads(path.read_text())
    owners = source["rows"][0]["site"]["collectionunit"]["dataset"]["samples"]
    bounds = [[5410, 5410], [5500, 5590]]
    for owner, (younger, older) in zip(owners, bounds, strict=True):
        owner["ages"][0].update(ageyounger=younger, ageolder=older)
    raw = (
        json.dumps(source)
        .replace(f'"{field}": 5410', f'"{field}": {literal}', 1)
        .encode()
    )
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    sample = request["regional"]["samples"][0]
    sample["age_bounds_status"] = "reported"
    sample["reported_age_bounds_bp"] = bounds
    destination = tmp_path / "point-product"
    if admitted:
        validate_request(request, input_root=tmp_path)
        product = run_lra_request(request, input_root=tmp_path, destination=destination)
        manifest = read_lra_product(
            product.directory, expected_manifest_sha256=product.manifest_sha256
        ).manifest()
        assert manifest["chronology_posture"] == (
            "conditional_point_membership_reported_bounds_not_propagated"
        )
        from tests.unit.reporting.lra_products.support import geometry_fixture

        geometry_path = tmp_path / "point-geometry.json"
        geometry_path.write_text(
            json.dumps(geometry_fixture(product.directory, request))
        )
        report = render_lra_report(
            product.directory,
            expected_manifest_sha256=product.manifest_sha256,
            geometry_path=geometry_path,
            expected_geometry_sha256=hashlib.sha256(
                geometry_path.read_bytes()
            ).hexdigest(),
            destination=tmp_path / "point-report",
        )
        rows = json.loads((report.directory / "model-estimates.json").read_bytes())
        assert rows and all(row["reported_age_bounds_bp"] == bounds for row in rows)
    else:
        with pytest.raises(LRARefusal, match="native point.*bounds"):
            run_lra_request(request, input_root=tmp_path, destination=destination)
        assert not destination.exists()


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("claim", ["native", "bounds", "both"])
def test_synthetic_point_series_refuses_source_claims_on_every_row(
    tmp_path: Path, reverse: bool, claim: str
) -> None:
    request = point_request(tmp_path)
    first = request["regional"]["samples"][0]
    second = {**first, "sample_id": "regional-2", "coordinate": 2}
    if claim in {"native", "both"}:
        second["native_source"] = {
            "provider": "neotoma",
            "dataset_id": 9,
            "collection_unit_id": 8,
            "chronology_id": 10,
            "sample_ids": [11, 12],
            "taxon_ids": [1, 2],
            "full_pollen_nisp": 120,
        }
    if claim in {"bounds", "both"}:
        second["age_bounds_status"] = "reported"
        second["reported_age_bounds_bp"] = [[5300, 5500], [5500, 5700]]
    request["regional"]["samples"] = [second, first] if reverse else [first, second]
    with pytest.raises(LRARefusal) as error:
        run_lra_request(request, input_root=tmp_path, destination=tmp_path / "product")
    assert error.value.reason_code == "invalid_point_source"
    assert not (tmp_path / "product").exists()


@pytest.mark.parametrize("reverse", [False, True])
def test_synthetic_point_series_without_source_claims_remains_valid(
    tmp_path: Path, reverse: bool
) -> None:
    request = point_request(tmp_path)
    first = request["regional"]["samples"][0]
    second = {**first, "sample_id": "regional-2", "coordinate": 2}
    request["regional"]["samples"] = [second, first] if reverse else [first, second]
    product = run_lra_request(
        request, input_root=tmp_path, destination=tmp_path / "product"
    )
    manifest = read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    ).manifest()
    assert manifest["included_sample_count"] == 2
    assert manifest["chronology_posture"] == (
        "conditional_point_membership_bounds_not_reported"
    )


def test_native_window_cannot_silently_omit_an_eligible_sample(tmp_path: Path) -> None:
    request = source_request(tmp_path)
    sample = request["regional"]["samples"][0]
    sample["age_points_bp"] = [5410]
    sample["counts"] = [30, 20]
    sample["native_source"]["sample_ids"] = [11]
    sample["native_source"]["full_pollen_nisp"] = 60
    with pytest.raises(LRARefusal) as error:
        validate_request(request, input_root=tmp_path)
    assert error.value.reason_code == "invalid_point_source"


@pytest.mark.parametrize("change", ["counts", "full_denominator", "unknown_source"])
def test_source_point_membership_refuses_unbound_claims(
    tmp_path: Path, change: str
) -> None:
    request = source_request(tmp_path)
    sample = request["regional"]["samples"][0]
    if change == "counts":
        sample["counts"] = [61, 40]
    elif change == "full_denominator":
        sample["native_source"]["full_pollen_nisp"] = 100
    else:
        del sample["native_source"]
    with pytest.raises(LRARefusal):
        validate_request(request, input_root=tmp_path)


@pytest.mark.parametrize(
    "change",
    [
        "reported_bounds",
        "missing_taxon",
        "wrong_chronology",
        "wrong_inner_dataset",
        "wrong_chronology_model",
        "unrepresentable_age",
    ],
)
def test_rehashed_native_source_cannot_hide_changed_support(
    tmp_path: Path, change: str
) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    source = json.loads(path.read_text())
    sample = source["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][0]
    if change == "reported_bounds":
        sample["ages"][0]["ageyounger"] = 5400
    elif change == "missing_taxon":
        sample["datum"] = [row for row in sample["datum"] if row["taxonid"] != 2]
    elif change == "wrong_chronology":
        sample["ages"][0]["chronologyid"] = 99
    elif change == "wrong_inner_dataset":
        source["rows"][0]["site"]["collectionunit"]["dataset"]["datasetid"] = 99
    elif change == "unrepresentable_age":
        sample["ages"][0]["age"] = 10**400
    else:
        source["rows"][0]["site"]["collectionunit"]["chronologies"][0]["chronology"][
            "chronology"
        ]["modelagetype"] = "Radiocarbon years BP"
    raw = json.dumps(source).encode()
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    with pytest.raises(LRARefusal) as error:
        validate_request(request, input_root=tmp_path)
    assert error.value.reason_code == "invalid_point_source"


def test_native_point_window_uses_exact_decimal_membership(tmp_path: Path) -> None:
    for token, included in (
        ("5399.9999999999999", False),
        ("5400", True),
        ("5600", False),
    ):
        request = source_request(tmp_path)
        path = tmp_path / "raw_snapshot.txt"
        raw = path.read_bytes().replace(b'"age": 5410', b'"age": ' + token.encode(), 1)
        path.write_bytes(raw)
        request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
        sample = request["regional"]["samples"][0]
        sample["age_points_bp"][0] = float(token)
        if not included:
            with pytest.raises(LRARefusal) as error:
                validate_request(request, input_root=tmp_path)
            assert error.value.reason_code == (
                "invalid_point_source"
                if token == "5399.9999999999999"
                else "sample_outside_declared_bin"
            )
            sample["age_points_bp"] = [5590]
            sample["counts"] = [30, 20]
            sample["native_source"]["sample_ids"] = [12]
            sample["native_source"]["full_pollen_nisp"] = 60
        assert validate_request(request, input_root=tmp_path).payload() == request


def test_native_decimal_upper_edge_and_unrepresentable_values_refuse_safely(
    tmp_path: Path,
) -> None:
    for token, admitted in (
        ("5599.9999999999999", False),
        ("5600.0000000000001", True),
        ("1e999999999999999999999999999", False),
    ):
        request = source_request(tmp_path)
        path = tmp_path / "raw_snapshot.txt"
        raw = path.read_bytes().replace(b'"age": 5410', b'"age": ' + token.encode(), 1)
        path.write_bytes(raw)
        request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
        sample = request["regional"]["samples"][0]
        if token == "5599.9999999999999":
            sample["age_points_bp"][0] = float(token)
            with pytest.raises(LRARefusal) as rounded:
                validate_request(request, input_root=tmp_path)
            assert rounded.value.reason_code == "sample_outside_declared_bin"
        sample["age_points_bp"] = [5590]
        sample["counts"] = [30, 20]
        sample["native_source"]["sample_ids"] = [12]
        sample["native_source"]["full_pollen_nisp"] = 60
        if admitted:
            assert validate_request(request, input_root=tmp_path).payload() == request
        else:
            with pytest.raises(LRARefusal) as error:
                validate_request(request, input_root=tmp_path)
            assert error.value.reason_code == "invalid_point_source"


def test_native_point_membership_uses_canonical_decimal_bin_boundary(
    tmp_path: Path,
) -> None:
    for token, accepted in (("5400.1", True), ("5400.0999999999999", False)):
        request = source_request(tmp_path)
        path = tmp_path / "raw_snapshot.txt"
        raw = path.read_bytes().replace(b'"age": 5410', b'"age": ' + token.encode(), 1)
        path.write_bytes(raw)
        request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
        request["temporal_matching"]["bins"][0]["younger_bp"] = 5400.1
        request["regional"]["samples"][0]["age_points_bp"][0] = 5400.1
        assert (
            json.loads(json.dumps(request))["temporal_matching"]["bins"][0][
                "younger_bp"
            ]
            == 5400.1
        )
        if accepted:
            assert validate_request(request, input_root=tmp_path).payload() == request
        else:
            with pytest.raises(LRARefusal) as error:
                validate_request(request, input_root=tmp_path)
            assert error.value.reason_code == "invalid_point_source"


def test_native_point_reader_preserves_numeric_tokens_and_refuses_duplicate_keys(
    tmp_path: Path,
) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    original = path.read_bytes()
    exact = original.replace(b'"age": 5410', b'"age": 5410.000000000000001', 1)
    path.write_bytes(exact)
    request["evidence"][0]["sha256"] = hashlib.sha256(exact).hexdigest()
    assert validate_request(request, input_root=tmp_path).payload() == request

    duplicate = exact.replace(
        b'"age": 5410.000000000000001',
        b'"age": 5410.000000000000001, "age": 5410.000000000000001',
        1,
    )
    path.write_bytes(duplicate)
    request["evidence"][0]["sha256"] = hashlib.sha256(duplicate).hexdigest()
    with pytest.raises(LRARefusal) as error:
        validate_request(request, input_root=tmp_path)
    assert error.value.reason_code == "invalid_point_source"


def test_native_point_reader_rechecks_bytes_with_bounded_decoding_cache(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.analysis.lra.inputs.point_age_source import _matching_sites

    _matching_sites.cache_clear()
    try:
        request = source_request(tmp_path)
        path = tmp_path / "raw_snapshot.txt"
        original = path.read_bytes()
        validate_request(request, input_root=tmp_path)
        validate_request(request, input_root=tmp_path)
        info = _matching_sites.cache_info()
        assert (info.misses, info.hits, info.currsize, info.maxsize) == (1, 1, 1, 1)

        # A warmed cache must not hide a source change or a newly duplicated key.
        changed = original + b" "
        path.write_bytes(changed)
        with pytest.raises(LRARefusal) as error:
            validate_request(request, input_root=tmp_path)
        assert error.value.reason_code == "evidence_digest_mismatch"
        request["evidence"][0]["sha256"] = hashlib.sha256(changed).hexdigest()
        validate_request(request, input_root=tmp_path)
        assert _matching_sites.cache_info().misses == 2
        assert _matching_sites.cache_info().currsize == 1

        duplicate = original.replace(b'"age": 5410', b'"age": 5410, "age": 5410', 1)
        assert duplicate != original
        path.write_bytes(duplicate)
        request["evidence"][0]["sha256"] = hashlib.sha256(duplicate).hexdigest()
        with pytest.raises(LRARefusal) as error:
            validate_request(request, input_root=tmp_path)
        assert error.value.reason_code == "invalid_point_source"
    finally:
        _matching_sites.cache_clear()


def test_native_point_reader_refuses_dataset_id_hidden_by_float_rounding(
    tmp_path: Path,
) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    raw = path.read_bytes().replace(
        b'"datasetid": 9', b'"datasetid": 9.0000000000000001', 1
    )
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    with pytest.raises(LRARefusal) as error:
        validate_request(request, input_root=tmp_path)
    assert error.value.reason_code == "invalid_point_source"


def test_native_point_reader_refuses_identity_collisions_and_extreme_exponents(
    tmp_path: Path,
) -> None:
    changes = (
        (b'"sampleid": 11', b'"sampleid": 11.0000000000000001'),
        (
            b'"sampleid": 11, "ages": [{"chronologyid": 10',
            b'"sampleid": 11, "ages": [{"chronologyid": 10.0000000000000001',
        ),
        (b'"age": 5410', b'"age": 1e309'),
        (b'"age": 5410', b'"age": 1e-999999999999999999999999999'),
    )
    for old, new in changes:
        request = source_request(tmp_path)
        path = tmp_path / "raw_snapshot.txt"
        raw = path.read_bytes()
        assert old in raw
        raw = raw.replace(old, new, 1)
        path.write_bytes(raw)
        request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
        with pytest.raises(LRARefusal) as error:
            validate_request(request, input_root=tmp_path)
        assert error.value.reason_code == "invalid_point_source"

    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    source = json.loads(path.read_bytes())
    ages = source["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][0]["ages"]
    ages.append(dict(ages[0]))
    raw = json.dumps(source).encode()
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    with pytest.raises(LRARefusal) as error:
        validate_request(request, input_root=tmp_path)
    assert error.value.reason_code == "invalid_point_source"


def test_native_point_window_refuses_omitted_adjacent_owner(tmp_path: Path) -> None:
    request = source_request(tmp_path)
    path = tmp_path / "raw_snapshot.txt"
    raw = path.read_bytes().replace(b'"age": 5410', b'"age": 5400.1', 1)
    raw = raw.replace(b'"age": 5590', b'"age": 5400.1000000000001', 1)
    path.write_bytes(raw)
    request["evidence"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
    request["temporal_matching"]["bins"][0]["younger_bp"] = 5400.1
    sample = request["regional"]["samples"][0]
    sample["age_points_bp"] = [5400.1]
    sample["counts"] = [30, 20]
    sample["native_source"]["sample_ids"] = [11]
    sample["native_source"]["full_pollen_nisp"] = 60
    with pytest.raises(LRARefusal) as error:
        validate_request(request, input_root=tmp_path)
    assert error.value.reason_code == "invalid_point_source"
    sample["age_points_bp"] = [5400.1, 5400.1]
    sample["counts"] = [60, 40]
    sample["native_source"]["sample_ids"] = [11, 12]
    sample["native_source"]["full_pollen_nisp"] = 120
    assert validate_request(request, input_root=tmp_path).payload() == request
