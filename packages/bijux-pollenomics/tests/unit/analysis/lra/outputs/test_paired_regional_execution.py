"""Actual paired products bind their regional child before projection."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution.service import run_lra_request
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from tests.unit.analysis.lra.outputs.test_point_request_contract import (
    _encoded,
    _reseal,
)
from tests.unit.analysis.lra.support import request_fixture


@pytest.mark.parametrize(
    "change", ["request_geometry", "child_identity", "missing_child"]
)
def test_paired_regional_execution_disagreements_refuse(
    tmp_path: Path, change: str
) -> None:
    request = request_fixture(tmp_path, "lra")
    product = run_lra_request(
        request, input_root=tmp_path, destination=tmp_path / "product"
    )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    if change == "request_geometry":
        request["regional"]["basin"]["diameter_m"] = 600
    elif change == "missing_child":
        (product.directory / "numerical/regional_reveals/run_manifest.json").unlink()
    else:
        path = product.directory / "numerical/regional_reveals/run_manifest.json"
        child = json.loads(path.read_bytes())
        child["parameters"]["basin_diameter_m"] = 600
        path.write_bytes(_encoded(child))
    digest = _reseal(product.directory, request)
    with pytest.raises(LRARefusal):
        read_lra_product(product.directory, expected_manifest_sha256=digest)
