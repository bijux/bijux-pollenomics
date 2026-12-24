"""Exercise ordered-ring summary publication and historical replay."""

from copy import deepcopy
import csv
import json
import math
from pathlib import Path
import shutil

import numpy as np
import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.uncertainty.api import (
    JointLRAPlan,
    read_joint_lra_ensemble,
    run_joint_lra_ensemble,
)
from bijux_pollenomics.analysis.lra.uncertainty.contracts import canonical, digest
from bijux_pollenomics.analysis.lra.uncertainty.reading import (
    denominators,
    scientific_identity,
)
from bijux_pollenomics.analysis.lra.uncertainty.statistics import summaries
from bijux_pollenomics.reporting.lra_products.joint.api import render_joint_lra_report

from .test_contracts import fixture, requires_engine, update_base


@requires_engine
def test_ordered_joint_keeps_rings_with_equal_three_decimal_display(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source"
    base, plan = fixture(source)
    base["configuration"]["love"].update(
        ring_identity_profile="ordered-ring-id-v1", max_ring=2
    )
    first = base["rings"][0]
    first.update(outer_m=100.00015, mean_m=100.0001)
    first["ring_area_m2"] = math.pi * (first["outer_m"] ** 2 - first["inner_m"] ** 2)
    first["terrestrial_area_m2"] = first["ring_area_m2"]
    second = {
        **first,
        "inner_m": first["outer_m"],
        "outer_m": 200,
        "mean_m": 100.0002,
    }
    second["ring_area_m2"] = math.pi * (second["outer_m"] ** 2 - second["inner_m"] ** 2)
    second["terrestrial_area_m2"] = second["ring_area_m2"]
    base["rings"].append(second)
    update_base(source, base, plan)
    product = run_joint_lra_ensemble(
        JointLRAPlan.from_dict(plan), input_root=source, destination=tmp_path / "joint"
    )
    manifest = read_joint_lra_ensemble(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    ).manifest()
    local = [
        row
        for row in manifest["summaries"]["target"]["coordinates"]
        if row["role"] == "local"
    ]
    assert [row["ring_id"] for row in local] == ["ring_1", "ring_1", "ring_2", "ring_2"]
    assert local[0]["ring_mean_m"] != local[2]["ring_mean_m"]
    # A three-decimal presentation collides; retained means stay distinct.
    assert f"{local[0]['ring_mean_m']:.3f}" == f"{local[2]['ring_mean_m']:.3f}"


@requires_engine
def test_ordered_missing_cover_retains_and_reopens_real_child(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_lra.reconstruction import analytical

    source = tmp_path / "source"
    base, plan = fixture(source)
    base["configuration"]["love"].update(
        ring_identity_profile="ordered-ring-id-v1",
        analytical_cover_policy="source-raw",
    )
    update_base(source, base, plan)
    # Simulate a nonfinite engine draw, then use the real child writer and reader.
    monkeypatch.setattr(
        analytical, "_lov_arrays", lambda *_args, **_kwargs: np.array([np.nan, np.nan])
    )
    product = run_joint_lra_ensemble(
        JointLRAPlan.from_dict(plan), input_root=source, destination=tmp_path / "joint"
    )
    manifest = read_joint_lra_ensemble(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    ).manifest()
    assert manifest["schema_version"] == "lra-joint-product.v3"
    assert manifest["status"] == "incomplete"
    assert all(row["reason_code"] == "missing_child_cover" for row in manifest["rows"])
    for row in manifest["rows"]:
        cover = product.directory / row["child"] / "numerical/local_love/cover_mean.csv"
        with cover.open(encoding="utf-8", newline="") as stream:
            assert list(csv.reader(stream))[1][1:] == ["", ""]
    legacy = deepcopy(manifest)
    legacy["schema_version"] = "lra-joint-product.v2"
    legacy["scientific_content_sha256"] = digest(canonical(scientific_identity(legacy)))
    encoded = canonical(legacy)
    (product.directory / "manifest.json").write_bytes(encoded)
    with pytest.raises(
        LRARefusal, match="Legacy product has an unknown refusal reason"
    ):
        read_joint_lra_ensemble(
            product.directory, expected_manifest_sha256=digest(encoded)
        )
    altered = deepcopy(manifest)
    altered["rows"][0]["reason_code"] = "nonfinite_child_cover"
    altered["scientific_content_sha256"] = digest(
        canonical(scientific_identity(altered))
    )
    encoded = canonical(altered)
    (product.directory / "manifest.json").write_bytes(encoded)
    with pytest.raises(LRARefusal, match="missing-cover refusal reason differs"):
        read_joint_lra_ensemble(
            product.directory, expected_manifest_sha256=digest(encoded)
        )


@requires_engine
def test_joint_product_reopens_ordered_ring_geometry(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source"
    base, plan = fixture(source)
    base["configuration"]["love"].update(
        ring_identity_profile="ordered-ring-id-v1", max_ring=2
    )
    first = base["rings"][0]
    base["rings"].append(
        {
            **first,
            "inner_m": 200,
            "outer_m": 400,
            "mean_m": 300,
            "ring_area_m2": math.pi * (400**2 - 200**2),
            "terrestrial_area_m2": math.pi * (400**2 - 200**2),
        }
    )
    update_base(source, base, plan)
    product = run_joint_lra_ensemble(
        JointLRAPlan.from_dict(plan), input_root=source, destination=tmp_path / "joint"
    )
    manifest = read_joint_lra_ensemble(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    ).manifest()
    assert manifest["schema_version"] == "lra-joint-product.v3"
    assert manifest["status"] == "complete"
    coordinates = manifest["summaries"]["target"]["coordinates"]
    local = [row for row in coordinates if row["role"] == "local"]
    assert [row["ring_id"] for row in local] == ["ring_1", "ring_1", "ring_2", "ring_2"]
    assert [row["ring_mean_m"] for row in local] == [100, 100, 300, 300]
    assert [row["ring_inner_m"] for row in local] == [20, 20, 200, 200]

    report = render_joint_lra_report(
        product.directory,
        expected_manifest_sha256=product.manifest_sha256,
        destination=tmp_path / "report",
    )
    report_summary = json.loads((report.directory / "joint-summary.json").read_text())
    assert report_summary["schema_version"] == "lra-joint-summary-download.v3"
    with (report.directory / "means.csv").open(newline="", encoding="utf-8") as stream:
        means = list(csv.DictReader(stream))
    local_means = [row for row in means if row["role"] == "local"]
    assert [row["ring_id"] for row in local_means] == [
        "ring_1",
        "ring_1",
        "ring_2",
        "ring_2",
    ]
    assert [float(row["ring_inner_m"]) for row in local_means] == [20, 20, 200, 200]
    with (report.directory / "covariance.csv").open(
        newline="", encoding="utf-8"
    ) as stream:
        covariance = list(csv.DictReader(stream))
    assert {row["row_ring_id"] for row in covariance} >= {"ring_1", "ring_2"}
    assert {row["column_ring_id"] for row in covariance} >= {"ring_1", "ring_2"}
    html = (report.directory / "index.html").read_text(encoding="utf-8")
    assert "ring_1 [20" in html and "ring_2 [200" in html

    # Reconstruct the historical v2 outcome: the old reader rejected finite
    # ordered child tables at the absent legacy `index` field.
    historic = deepcopy(manifest)
    historic["schema_version"] = "lra-joint-product.v2"
    for row in historic["rows"]:
        if row["status"] == "success":
            row.pop("coordinates")
            row.pop("values")
            row.update(
                status="refused", reason_code="nonfinite_child_cover", detail="'index'"
            )
    historic["status"] = "incomplete"
    historic["denominators"] = denominators(historic["rows"])
    historic["summaries"] = summaries(historic["rows"], ["target"])
    historic["scientific_content_sha256"] = digest(
        canonical(scientific_identity(historic))
    )
    historic_path = tmp_path / "historical-v2"
    shutil.copytree(product.directory, historic_path)
    encoded = canonical(historic)
    (historic_path / "manifest.json").write_bytes(encoded)
    reopened = read_joint_lra_ensemble(
        historic_path, expected_manifest_sha256=digest(encoded)
    ).manifest()
    assert reopened["schema_version"] == "lra-joint-product.v2"
    assert all(
        row["reason_code"] == "nonfinite_child_cover" for row in reopened["rows"]
    )


@requires_engine
@pytest.mark.parametrize(
    "seed_profile", ["position-v1", "coordinate-rational-sha256-v1"]
)
def test_ordered_children_accept_normalized_method_and_parent_seed(
    tmp_path: Path, seed_profile: str
) -> None:
    source = tmp_path / "source"
    base, plan = fixture(source)
    base["configuration"]["series_seed_profile"] = seed_profile
    base["configuration"]["love"].update(
        method=" Analytical ", ring_identity_profile="ordered-ring-id-v1"
    )
    update_base(source, base, plan)
    product = run_joint_lra_ensemble(
        JointLRAPlan.from_dict(plan), input_root=source, destination=tmp_path / "joint"
    )
    manifest = read_joint_lra_ensemble(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    ).manifest()
    assert manifest["status"] == "complete"
    assert len(manifest["rows"]) == 4
    assert all(row["status"] == "success" for row in manifest["rows"])


@requires_engine
def test_unrounded_child_precision_uses_normalized_profile_at_readback(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source"
    base, plan = fixture(source)
    base["method_profile"] = "unrounded-reveals-analytical-v1"
    base["configuration"]["reveals"]["draw_precision"] = " Unrounded-V1 "
    base["configuration"]["love"].update(
        method=" Analytical ", ring_identity_profile="ordered-ring-id-v1"
    )
    update_base(source, base, plan)
    product = run_joint_lra_ensemble(
        JointLRAPlan.from_dict(plan), input_root=source, destination=tmp_path / "joint"
    )
    manifest = read_joint_lra_ensemble(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    ).manifest()
    assert manifest["status"] == "complete"
    assert all(row["status"] == "success" for row in manifest["rows"])
