"""Point-age contracts reject resealed disagreements in the retained product."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.inputs.point_age_source import validate_point_source
from bijux_pollenomics.analysis.lra.outputs.contracts import request_metadata
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics.core.repository import find_repository_root


def _encoded(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def _digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _reseal(product: Path, request: dict[str, Any]) -> str:
    manifest = json.loads((product / "manifest.json").read_bytes())
    (product / "request.json").write_bytes(_encoded(request))
    identity = _digest(_encoded(request).rstrip(b"\n"))
    manifest.update(request_metadata(request))
    manifest["request_sha256"] = identity
    manifest["scientific_identity"]["request_sha256"] = identity
    manifest["scientific_identity"]["engine_scientific_manifest"] = json.loads(
        (product / "scientific_manifest.json").read_bytes()
    )
    manifest["scientific_identity"]["numerical_files"] = {
        path.relative_to(product / "numerical").as_posix(): _digest(path.read_bytes())
        for path in (product / "numerical").rglob("*")
        if path.is_file()
        and path.name
        not in {"run_manifest.json", "checksums.json", "sha256_manifest.json"}
    }
    manifest["scientific_content_sha256"] = _digest(
        _encoded(manifest["scientific_identity"])
    )
    manifest["files"] = {
        path.relative_to(product).as_posix(): _digest(path.read_bytes())
        for path in product.rglob("*")
        if path.is_file() and path.name != "manifest.json"
    }
    (product / "manifest.json").write_bytes(_encoded(manifest))
    return _digest((product / "manifest.json").read_bytes())


@pytest.mark.parametrize(
    "case",
    [
        "upper",
        "sample_axis",
        "taxon_axis",
        "bounds",
        "disjoint",
        "synthetic_bounds",
        "denominator",
        "missing_native",
    ],
)
def test_resealed_native_point_disagreements_are_refused(
    tmp_path: Path, case: str
) -> None:
    source = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )
    product = tmp_path / "product"
    shutil.copytree(source, product)
    read_lra_product(product)
    request = json.loads((product / "request.json").read_bytes())
    sample = request["regional"]["samples"][0]
    if case == "upper":
        sample["age_points_bp"][0] = 100
    elif case == "sample_axis":
        sample["age_points_bp"].pop()
    elif case == "taxon_axis":
        sample["native_source"]["taxon_ids"].pop()
    elif case == "bounds":
        sample["age_bounds_status"] = "reported"
        sample["reported_age_bounds_bp"] = [[2, 1], [2, 3]]
    elif case == "disjoint":
        sample["age_bounds_status"] = "reported"
        sample["reported_age_bounds_bp"] = [[5000, 6000], [5000, 6000]]
    elif case == "synthetic_bounds":
        request["data_kind"] = "synthetic"
        del sample["native_source"]
        sample["age_bounds_status"] = "reported"
        sample["reported_age_bounds_bp"] = [[0, 100], [0, 100]]
    elif case == "missing_native":
        del sample["native_source"]
    else:
        sample["native_source"]["full_pollen_nisp"] = 5
    digest = _reseal(product, request)
    with pytest.raises(LRARefusal):
        read_lra_product(product, expected_manifest_sha256=digest)


def test_reported_bound_endpoints_are_inclusive_in_saved_native_profile(
    tmp_path: Path,
) -> None:
    source = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )
    product = tmp_path / "product"
    shutil.copytree(source, product)
    request = json.loads((product / "request.json").read_bytes())
    sample = request["regional"]["samples"][0]
    sample["age_bounds_status"] = "reported"
    sample["reported_age_bounds_bp"] = [
        [point, point] for point in sample["age_points_bp"]
    ]
    digest = _reseal(product, request)
    read_lra_product(product, expected_manifest_sha256=digest)


def test_retained_krageholm_bounds_match_native_source_and_saved_product() -> None:
    root = find_repository_root(__file__)
    product = (
        root
        / "reports/science/pollen-reconstruction/krageholm-regional-source-support"
        / "geometry-sensitivity/declared-radius"
    )
    request = json.loads((product / "request.json").read_bytes())
    sample = request["regional"]["samples"][0]
    assert sample["native_source"]["dataset_id"] == 23013
    assert sample["native_source"]["chronology_id"] == 13366
    assert sample["age_points_bp"] == [2701, 2826, 2957, 3093]
    assert sample["reported_age_bounds_bp"] == [
        [2203, 3272],
        [2320, 3404],
        [2441, 3541],
        [2569, 3683],
    ]
    validate_point_source(request, root)
    read_lra_product(
        product,
        expected_manifest_sha256="2d304496c0eb50ab6c2e5280f8fc683b7a988071171112b613dc0ca6816020f6",
    )


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("Betula.mean", "-1"),
        ("Betula.mean", "101"),
        ("Betula.sd", "-1"),
        ("Betula.q10", "90"),
        ("coordinate", "1e-400"),
    ],
)
def test_resealed_regional_values_and_underflow_are_refused(
    tmp_path: Path, column: str, value: str
) -> None:
    import csv

    source = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )
    product = tmp_path / "product"
    shutil.copytree(source, product)
    request = json.loads((product / "request.json").read_bytes())
    table = product / "numerical/reconstruction.csv"
    with table.open(newline="") as stream:
        rows = list(csv.reader(stream))
    rows[1][rows[0].index(column)] = value
    with table.open("w", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerows(rows)
    digest = _reseal(product, request)
    with pytest.raises(LRARefusal):
        read_lra_product(product, expected_manifest_sha256=digest)


@pytest.mark.parametrize("field", ["diameter", "cutoff", "iterations"])
def test_resealed_execution_options_refuse_changed_request(
    tmp_path: Path, field: str
) -> None:
    source = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )
    product = tmp_path / "product"
    shutil.copytree(source, product)
    request = json.loads((product / "request.json").read_bytes())
    if field == "diameter":
        request["regional"]["basin"]["diameter_m"] = 276
    elif field == "cutoff":
        request["configuration"]["reveals"]["region_cutoff_m"] = 200000
    else:
        request["configuration"]["reveals"]["iterations"] = 10
    digest = _reseal(product, request)
    with pytest.raises(LRARefusal):
        read_lra_product(product, expected_manifest_sha256=digest)


def test_missing_regional_statistics_remain_missing(tmp_path: Path) -> None:
    import csv

    source = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )
    product = tmp_path / "product"
    shutil.copytree(source, product)
    request = json.loads((product / "request.json").read_bytes())
    table = product / "numerical/reconstruction.csv"
    with table.open(newline="") as stream:
        rows = list(csv.reader(stream))
    for column in ("Betula.sd", "Betula.q10", "Betula.q90"):
        rows[1][rows[0].index(column)] = ""
    with table.open("w", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerows(rows)
    digest = _reseal(product, request)
    read_lra_product(product, expected_manifest_sha256=digest)


def test_unsupported_request_version_and_stale_pin_are_refused(tmp_path: Path) -> None:
    source = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )
    product = tmp_path / "product"
    shutil.copytree(source, product)
    old_digest = _digest((product / "manifest.json").read_bytes())
    request = json.loads((product / "request.json").read_bytes())
    request["schema_version"] = "lra-point-reveals-request.v99"
    digest = _reseal(product, request)
    with pytest.raises(LRARefusal, match="expected digest"):
        read_lra_product(product, expected_manifest_sha256=old_digest)
    with pytest.raises(LRARefusal, match="schema version"):
        read_lra_product(product, expected_manifest_sha256=digest)


def test_unsupported_result_schema_is_refused(tmp_path: Path) -> None:
    source = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )
    product = tmp_path / "product"
    shutil.copytree(source, product)
    request = json.loads((product / "request.json").read_bytes())
    path = product / "numerical/result_contract.json"
    contract = json.loads(path.read_bytes())
    contract["schema_version"] = "99.0.0"
    path.write_bytes(_encoded(contract))
    digest = _reseal(product, request)
    with pytest.raises(LRARefusal, match="result contract"):
        read_lra_product(product, expected_manifest_sha256=digest)


def test_retained_product_marks_parameter_digest_unverified() -> None:
    product = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )
    assert (
        read_lra_product(product).regional_parameter_identity
        == "not_verified_requires_separate_typed_input_check"
    )


@pytest.mark.parametrize("field", ["ppe", "fallspeed_m_s"])
def test_opt_in_typed_parameter_digest_refuses_resealed_changes(
    tmp_path: Path, field: str
) -> None:
    source = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )
    product = tmp_path / "product"
    shutil.copytree(source, product)
    original = _digest((product / "manifest.json").read_bytes())
    verified = read_lra_product(
        product,
        expected_manifest_sha256=original,
        require_verified_regional_parameters=True,
    )
    assert verified.regional_parameter_identity == "verified_typed_parameter_identity"
    request = json.loads((product / "request.json").read_bytes())
    request["parameters"][0][field] *= 1.5
    digest = _reseal(product, request)
    with pytest.raises(LRARefusal, match="expected digest"):
        read_lra_product(product, expected_manifest_sha256=original)
    assert (
        read_lra_product(
            product, expected_manifest_sha256=digest
        ).regional_parameter_identity
        == "not_verified_requires_separate_typed_input_check"
    )
    with pytest.raises(LRARefusal, match="Typed parameter digest differs"):
        read_lra_product(
            product,
            expected_manifest_sha256=digest,
            require_verified_regional_parameters=True,
        )


def test_historical_missing_typed_witness_is_explicitly_unavailable(
    tmp_path: Path,
) -> None:
    source = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )
    product = tmp_path / "product"
    shutil.copytree(source, product)
    request = json.loads((product / "request.json").read_bytes())
    for path in (
        product / "scientific_manifest.json",
        product / "numerical/run_manifest.json",
    ):
        manifest = json.loads(path.read_bytes())
        del manifest["parameters"]["typed_input_identity"]
        path.write_bytes(_encoded(manifest))
    digest = _reseal(product, request)
    assert (
        read_lra_product(
            product, expected_manifest_sha256=digest
        ).regional_parameter_identity
        == "not_verified_requires_separate_typed_input_check"
    )
    with pytest.raises(LRARefusal, match="witness is unavailable"):
        read_lra_product(
            product,
            expected_manifest_sha256=digest,
            require_verified_regional_parameters=True,
        )


def test_parameter_check_is_lazy_and_missing_engine_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics.analysis.lra.engine import discovery

    product = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )

    def refuse_engine(**kwargs: Any) -> Any:
        raise LRARefusal("lra_extension_missing", "controlled missing optional engine")

    monkeypatch.setattr(discovery, "load_engine", refuse_engine)
    monkeypatch.setattr(
        "bijux_pollenomics.analysis.lra.outputs.reveals_parameters.load_engine",
        refuse_engine,
    )
    assert (
        read_lra_product(product).regional_parameter_identity
        == "not_verified_requires_separate_typed_input_check"
    )
    with pytest.raises(LRARefusal, match="unavailable in this environment"):
        read_lra_product(product, require_verified_regional_parameters=True)


def test_older_engine_without_typed_api_is_explicitly_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    product = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )
    monkeypatch.setattr(
        "bijux_pollenomics.analysis.lra.outputs.reveals_parameters.load_engine",
        lambda: SimpleNamespace(api=SimpleNamespace()),
    )
    with pytest.raises(LRARefusal, match="unavailable in this environment"):
        read_lra_product(product, require_verified_regional_parameters=True)
