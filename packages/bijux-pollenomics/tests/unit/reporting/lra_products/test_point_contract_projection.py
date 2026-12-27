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
    "mutation", ["point", "denominator", "diameter", "negative_sd", "underflow"]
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
