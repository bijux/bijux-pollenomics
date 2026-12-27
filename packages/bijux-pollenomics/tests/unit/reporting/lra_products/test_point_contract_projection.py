"""Actual report refuses altered, independently re-identified point products."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import shutil

import pytest

from bijux_pollenomics.core.repository import find_repository_root
from bijux_pollenomics.reporting.lra_products.contracts import LRAPresentationRefusal
from tests.unit.analysis.lra.outputs.test_point_request_contract import _reseal

from .support import geometry_fixture
from .test_workflow import _render


@pytest.mark.parametrize(
    "mutation",
    ["point", "denominator", "diameter", "negative_sd", "underflow", "missing_native"],
)
def test_typed_report_refuses_resealed_point_disagreements(
    tmp_path: Path, mutation: str
) -> None:
    source = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )
    product = tmp_path / "product"
    shutil.copytree(source, product)
    request = json.loads((product / "request.json").read_bytes())
    sample = request["regional"]["samples"][0]
    if mutation == "point":
        sample["age_points_bp"][0] = 100
    elif mutation == "denominator":
        sample["native_source"]["full_pollen_nisp"] = 5
    elif mutation == "diameter":
        request["regional"]["basin"]["diameter_m"] = 276
    elif mutation == "missing_native":
        del sample["native_source"]
    else:
        table = product / "numerical/reconstruction.csv"
        with table.open(newline="") as stream:
            rows = list(csv.reader(stream))
        column = "Betula.sd" if mutation == "negative_sd" else "coordinate"
        rows[1][rows[0].index(column)] = "-1" if mutation == "negative_sd" else "1e-400"
        with table.open("w", newline="") as stream:
            csv.writer(stream, lineterminator="\n").writerows(rows)
    _reseal(product, request)
    with pytest.raises(LRAPresentationRefusal):
        _render(tmp_path, product, geometry_fixture(product, request))
    assert not (tmp_path / "report").exists()


def test_typed_report_can_require_actual_parameter_witness(tmp_path: Path) -> None:
    from bijux_pollenomics.reporting.lra_products.api import render_lra_report

    from .support import encoded, sha

    source = (
        find_repository_root(__file__)
        / "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product"
    )
    product = tmp_path / "product"
    shutil.copytree(source, product)
    request = json.loads((product / "request.json").read_bytes())
    geometry = geometry_fixture(product, request)
    geometry["sites"] = []
    geometry_path = tmp_path / "geometry.json"
    geometry_path.write_bytes(encoded(geometry))
    report = render_lra_report(
        product,
        expected_manifest_sha256=sha((product / "manifest.json").read_bytes()),
        geometry_path=geometry_path,
        expected_geometry_sha256=sha(geometry_path.read_bytes()),
        destination=tmp_path / "verified-report",
        require_verified_regional_parameters=True,
    )
    account = json.loads((report.directory / "manifest.json").read_bytes())
    assert account["regional_parameter_identity"] == "verified_typed_parameter_identity"
    assert (
        "match the engine's typed input digest"
        in (report.directory / "index.html").read_text()
    )
    request["parameters"][0]["ppe"] *= 1.5
    digest = _reseal(product, request)
    geometry = geometry_fixture(product, request)
    geometry["sites"] = []
    geometry_path.write_bytes(encoded(geometry))
    with pytest.raises(LRAPresentationRefusal, match="Typed parameter digest differs"):
        render_lra_report(
            product,
            expected_manifest_sha256=digest,
            geometry_path=geometry_path,
            expected_geometry_sha256=sha(geometry_path.read_bytes()),
            destination=tmp_path / "refused-report",
            require_verified_regional_parameters=True,
        )
    assert not (tmp_path / "refused-report").exists()


def test_report_can_require_native_source_correspondence(tmp_path: Path) -> None:
    from bijux_pollenomics.analysis.lra.api import run_lra_request
    from bijux_pollenomics.reporting.lra_products.api import render_lra_report
    from tests.unit.analysis.lra.inputs.test_point_age_request import source_request

    from .support import encoded, sha

    source = tmp_path / "source"
    source.mkdir()
    request = source_request(source)
    product = run_lra_request(
        request, input_root=source, destination=tmp_path / "product"
    )
    geometry = geometry_fixture(product.directory, request)
    geometry["sites"] = []
    path = tmp_path / "geometry.json"
    path.write_bytes(encoded(geometry))
    result = render_lra_report(
        product.directory,
        expected_manifest_sha256=product.manifest_sha256,
        geometry_path=path,
        expected_geometry_sha256=sha(path.read_bytes()),
        destination=tmp_path / "verified-source-report",
        native_source_input_root=source,
    )
    account = json.loads((result.directory / "manifest.json").read_bytes())
    assert (
        account["native_source_identity"] == "verified_retained_native_correspondence"
    )
    assert account["scientific_acceptance"] == "not_evaluated"
    assert (
        "not source-use authorization" in (result.directory / "index.html").read_text()
    )
    request["regional"]["samples"][0]["native_source"]["taxon_ids"].reverse()
    digest = _reseal(product.directory, request)
    geometry = geometry_fixture(product.directory, request)
    geometry["sites"] = []
    path.write_bytes(encoded(geometry))
    with pytest.raises(LRAPresentationRefusal):
        render_lra_report(
            product.directory,
            expected_manifest_sha256=digest,
            geometry_path=path,
            expected_geometry_sha256=sha(path.read_bytes()),
            destination=tmp_path / "refused-source-report",
            native_source_input_root=source,
        )
    assert not (tmp_path / "refused-source-report").exists()


def test_paired_report_refuses_reidentified_regional_geometry(tmp_path: Path) -> None:
    from bijux_pollenomics.analysis.lra.api import run_lra_request
    from tests.unit.analysis.lra.support import request_fixture

    request = request_fixture(tmp_path, "lra")
    product = run_lra_request(
        request, input_root=tmp_path, destination=tmp_path / "product"
    )
    _render(
        tmp_path,
        product.directory,
        geometry_fixture(product.directory, request),
        name="valid",
    )
    request["regional"]["basin"]["diameter_m"] = 600
    _reseal(product.directory, request)
    with pytest.raises(LRAPresentationRefusal, match="REVEALS execution"):
        _render(
            tmp_path,
            product.directory,
            geometry_fixture(product.directory, request),
            name="refused",
        )
    assert not (tmp_path / "refused").exists()
