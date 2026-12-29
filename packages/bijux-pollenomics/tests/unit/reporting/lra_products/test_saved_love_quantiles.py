"""Saved LOVE cover quantiles stay ordered through the reader and typed report."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics.reporting.lra_products.api import LRAPresentationRefusal

from .support import encoded, geometry_fixture, product_fixture, rebind, sha
from .test_workflow import _render


def _two_ring_product(
    root: Path, *, policy: str = "source-raw", identified: bool = False
) -> tuple[Path, dict[str, Any]]:
    product, request = product_fixture(root)
    request["rings"].append(
        {
            **request["rings"][0],
            "inner_m": 200,
            "outer_m": 400,
            "mean_m": 300,
            "ring_area_m2": math.pi * (400**2 - 200**2),
            "terrestrial_area_m2": math.pi * (400**2 - 200**2),
        }
    )
    love = request["configuration"]["love"]
    love.update(max_ring=2, analytical_cover_policy=policy)
    local = product / "numerical/local_love"
    contract_path = local / "result_contract.json"
    contract = json.loads(contract_path.read_bytes())
    contract["analytical_cover_policy"] = policy
    axis, first, second = "index", "100", "300"
    if identified:
        love["ring_identity_profile"] = "ordered-ring-id-v1"
        contract.update(
            schema_version="1.1.0",
            ring_identity_profile="ordered-ring-id-v1",
            ring_geometry_artifact="aux_ring_geometry.csv",
            ring_identity_scope="ordered-input-geometry",
            ring_indexed_samples={},
        )
        axis, first, second = "ring_id", "ring_1", "ring_2"
        (local / "aux_ring_geometry.csv").write_text(
            "ring_id,inner_m,outer_m,mean_m,within_max_ring\n"
            "ring_1,20,200,100,True\n"
            "ring_2,200,400,300,True\n"
        )
    contract_path.write_bytes(encoded(contract))

    def statistic(name: str, a: str, b: str) -> None:
        (local / f"cover_{name}.csv").write_text(
            f"{axis},Alnus,Betula\n{first},{a}\n{second},{b}\n"
        )

    statistic("mean", "0.25,0.75", "0.5,0.5")
    statistic("sd", "0,0", "0,0")
    statistic("q10", "0.2,0.7", "0.4,0.5")
    statistic("median", "0.25,0.75", "0.5,0.5")
    statistic("q90", "0.3,0.8", "0.6,1")
    (local / "aux_valid_ring.csv").write_text(
        f"{axis},valid\n{first},True\n{second},True\n"
    )
    rebind(product, request)
    return product, request


@pytest.mark.parametrize("identified", [False, True])
def test_valid_values_use_each_taxon_and_ring_without_joint_closure(
    tmp_path: Path, identified: bool
) -> None:
    product, request = _two_ring_product(
        tmp_path, policy="clip-and-renormalize", identified=identified
    )
    verified = read_lra_product(product)
    assert verified.manifest()["scientific_acceptance"] == "not_evaluated"
    presentation = _render(tmp_path, product, geometry_fixture(product, request))
    typed = json.loads((presentation.directory / "model-estimates.json").read_bytes())
    local_estimates = {
        (row["spatial_support"]["ring_index"], row["taxon"], row["statistic"]): (
            row["native_value"],
            row["source_locator"]["csv_row"],
        )
        for row in typed
        if row["role"] == "local"
    }
    assert len(local_estimates) == 20
    # The upper marginal quantiles in the first ring sum to 1.1. The next
    # ring illustrates equality and different order across, rather than within, taxa.
    assert local_estimates[(0, "Alnus", "q90")] == ("0.3", 2)
    assert local_estimates[(0, "Betula", "q90")] == ("0.8", 2)
    assert local_estimates[(1, "Betula", "q10")] == ("0.5", 3)
    assert local_estimates[(1, "Betula", "median")] == ("0.5", 3)
    assert local_estimates[(1, "Betula", "q90")] == ("1", 3)
    overview = (presentation.directory / "index.html").read_text()
    assert '<th scope="col">Radial or basin support</th>' in overview
    labels = dict(
        re.findall(
            r'<tr data-row-id="([^"]+)">[^\n]*?<td data-estimate-support>([^<]+)</td></tr>',
            overview,
        )
    )
    assert labels == {
        row["row_id"]: (
            "Regional basin"
            if row["role"] == "regional"
            else ("Ring index 0 · 20–200 m", "Ring index 1 · 200–400 m")[
                row["spatial_support"]["ring_index"]
            ]
        )
        for row in typed
    }


def test_signed_raw_and_missing_median_stay_visible(tmp_path: Path) -> None:
    product, request = _two_ring_product(tmp_path)
    local = product / "numerical/local_love"
    (local / "cover_q10.csv").write_text(
        "index,Alnus,Betula\n100,-0.5,1.2\n300,0.4,0.5\n"
    )
    (local / "cover_median.csv").write_text(
        "index,Alnus,Betula\n100,,1.3\n300,0.5,0.5\n"
    )
    (local / "cover_q90.csv").write_text(
        "index,Alnus,Betula\n100,-0.1,1.4\n300,0.6,0.6\n"
    )
    rebind(product, request)
    assert read_lra_product(product).product.directory == product
    report = _render(tmp_path, product, geometry_fixture(product, request))
    rows = json.loads((report.directory / "model-estimates.json").read_bytes())
    estimates = {
        (row["taxon"], row["statistic"]): (row["native_value"], row["missing_reason"])
        for row in rows
        if row["role"] == "local" and row["spatial_support"]["ring_index"] == 0
    }
    assert estimates["Alnus", "q10"] == ("-0.5", None)
    assert estimates["Betula", "q90"] == ("1.4", None)
    assert estimates["Alnus", "median"] == (None, "source_statistic_unavailable")
    overview = (report.directory / "index.html").read_text()
    missing = next(
        row
        for row in rows
        if row["role"] == "local"
        and row["taxon"] == "Alnus"
        and row["statistic"] == "median"
        and row["native_value"] is None
    )
    assert (
        f'<tr data-row-id="{missing["row_id"]}"><td>local</td><td>local-site</td>'
        "<td>Alnus</td><td>median</td><td>N/A</td><td>fraction</td>"
        "<td data-estimate-support>Ring index 0 · 20–200 m</td></tr>"
    ) in overview


@pytest.mark.parametrize(
    ("case", "member", "table", "detail"),
    [
        (
            "reversed",
            "cover_q10.csv",
            "index,Alnus,Betula\n100,0.95,0.7\n300,0.4,0.5\n",
            "taxon Alnus",
        ),
        (
            "median-below-lower",
            "cover_median.csv",
            "index,Alnus,Betula\n100,0.19,0.75\n300,0.5,0.5\n",
            "taxon Alnus",
        ),
        (
            "median-above-upper",
            "cover_median.csv",
            "index,Alnus,Betula\n100,0.31,0.75\n300,0.5,0.5\n",
            "taxon Alnus",
        ),
        (
            "ring-axis",
            "cover_q90.csv",
            "index,Alnus,Betula\n300,0.3,0.8\n100,0.6,0.6\n",
            "statistic axes",
        ),
        (
            "taxon-axis",
            "cover_q90.csv",
            "index,Betula,Alnus\n100,0.8,0.3\n300,0.6,0.6\n",
            "statistic axes",
        ),
        (
            "adjusted-negative",
            "cover_q10.csv",
            "index,Alnus,Betula\n100,-0.1,0.7\n300,0.4,0.5\n",
            "outside its bounds",
        ),
        (
            "adjusted-exact-upper",
            "cover_q90.csv",
            "index,Alnus,Betula\n100,1.00000000000000000000001,0.8\n300,0.6,0.6\n",
            "quantile is outside its bounds",
        ),
        (
            "same-binary64",
            "cover_q10.csv",
            "index,Alnus,Betula\n100,0.30000000000000000000001,0.7\n300,0.4,0.5\n",
            "quantiles are not ordered",
        ),
        (
            "ordered-ring-reversal",
            "cover_q90.csv",
            "ring_id,Alnus,Betula\nring_1,0.3,0.8\nring_2,0.6,0.49\n",
            "ring ring_2, taxon Betula",
        ),
        (
            "raw-auxiliary",
            "aux_raw_cover_q10.csv",
            "index,Alnus,Betula\n100,-0.5,1.3\n300,-0.2,1.1\n",
            "raw cover quantiles",
        ),
    ],
)
def test_reader_and_report_refuse_same_resealed_defect(
    tmp_path: Path, case: str, member: str, table: str, detail: str
) -> None:
    product, request = _two_ring_product(
        tmp_path,
        policy="clip-and-renormalize",
        identified=case == "ordered-ring-reversal",
    )
    local = product / "numerical/local_love"
    if case in {"reversed", "same-binary64"}:
        # Even with no median table, the two supplied endpoints must be ordered.
        (local / "cover_median.csv").unlink()
    if case == "adjusted-exact-upper":
        # The equal median and upper tokens are ordered and both round to one.
        (local / "cover_median.csv").write_text(
            "index,Alnus,Betula\n100,1.00000000000000000000001,0.75\n300,0.5,0.5\n"
        )
    if case == "raw-auxiliary":
        (local / "aux_raw_cover_q90.csv").write_text(
            "index,Alnus,Betula\n100,-0.7,1.5\n300,-0.1,1.2\n"
        )
    old_digest = sha((product / "manifest.json").read_bytes())
    (local / member).write_text(table)
    rebind(product, request)
    with pytest.raises(LRARefusal, match="Manifest differs from the expected digest"):
        read_lra_product(product, expected_manifest_sha256=old_digest)
    current_digest = sha((product / "manifest.json").read_bytes())
    with pytest.raises(LRARefusal, match=detail):
        read_lra_product(product, expected_manifest_sha256=current_digest)
    with pytest.raises(LRAPresentationRefusal, match=detail):
        _render(tmp_path, product, geometry_fixture(product, request))
    assert not (tmp_path / "report").exists()
