"""Saved regional means carry only declared, conditional axis semantics."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product

from tests.unit.reporting.lra_products.support import (
    geometry_fixture,
    product_fixture,
    rebind,
)
from tests.unit.reporting.lra_products.test_workflow import _render


def product_with_means(root: Path, means: list[str], *, axis: dict | None):
    product, request = product_fixture(root, operation="reveals")
    taxa = ["Alnus", "Betula", "Corylus"]
    request["taxa"] = taxa
    request["regional"]["samples"][0]["counts"] = [60, 30, 10]
    request["parameters"].append(
        {"taxon": "Corylus", "fallspeed_m_s": 0.024, "ppe": 4, "ppe_sd": 0}
    )
    if axis is not None:
        request["regional_cover_axis"] = axis
    header = ["Distance.weighting", "Basin.type", "coordinate"] + [
        f"{taxon}.{stat}"
        for stat in ("mean", "median", "q90", "q10", "sd")
        for taxon in taxa
    ]
    table = product / "numerical/reconstruction.csv"
    with table.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerow(["lsm unstable", "lake", "1", *means, *("",) * 12])
    (product / "numerical/deposition_factors.csv").write_text(
        "index,K\nAlnus,1\nBetula,1\nCorylus,1\n", encoding="utf-8"
    )
    manifest = rebind(product, request)
    return product, request, manifest


def declaration(**changes):
    return {
        "schema_version": "regional-cover-axis.v1",
        "relationship": "mutually_exclusive",
        "coverage": "exhaustive",
        "mean_population": "identical_replicates",
        "replicate_values": "exact_parts",
        "whole_basis": "common_nonnegative_total",
        "mean_rounding": "nearest_decimal",
        "mean_decimal_places": 2,
        "taxonomy_evidence_id": "taxa",
        "decision_evidence_id": "decision",
        **changes,
    }


def test_legacy_and_overlap_preserve_values_with_explicit_limitation(tmp_path: Path):
    for name, axis in (
        ("legacy", None),
        ("overlap", declaration(relationship="overlapping")),
    ):
        root = tmp_path / name
        root.mkdir()
        product, request, _ = product_with_means(root, ["99.00"] * 3, axis=axis)
        assert read_lra_product(product).product is not None
        report = _render(root, product, geometry_fixture(product, request))
        rows = json.loads((report.directory / "model-estimates.json").read_bytes())
        means = [row for row in rows if row["statistic"] == "mean"]
        assert len(means) == 3 and all(row["native_value"] == "99.00" for row in means)
        assert {row["regional_cover_axis"]["status"] for row in means} == {
            "not_declared" if axis is None else "unqualified"
        }
        assert (
            "not independent source authentication or scientific approval"
            in (report.directory / "index.html").read_text(encoding="utf-8")
            if axis
            else "No axis relationship"
            in (report.directory / "index.html").read_text(encoding="utf-8")
        )


@pytest.mark.parametrize(
    "means,axis",
    [
        (["30.00", "30.00", "40.00"], declaration()),
        (["30.00", "30.00", ""], declaration()),
        (["20.00", "30.00", "10.00"], declaration(coverage="partial")),
        (["50.00", "50.01", "0.00"], declaration()),
        (["50.00", "50.00", "0e-1000000"], declaration()),
    ],
)
def test_conditional_axis_accepts_valid_or_missing_means(
    tmp_path: Path, means: list[str], axis: dict
):
    product, request, _ = product_with_means(tmp_path, means, axis=axis)
    read_lra_product(product)
    report = _render(tmp_path, product, geometry_fixture(product, request))
    rows = json.loads((report.directory / "model-estimates.json").read_bytes())
    assert {row["regional_cover_axis"]["status"] for row in rows} == {
        "conditional_decimal_contract"
    }
    assert "not independent source authentication" in (
        report.directory / "index.html"
    ).read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "means", [["99.00"] * 3, ["60.00", "40.02", "0.00"], ["20.00", "20.00", "20.00"]]
)
def test_declared_exhaustive_axis_refuses_inconsistent_totals(
    tmp_path: Path, means: list[str]
):
    product, request, _ = product_with_means(tmp_path, means, axis=declaration())
    with pytest.raises(LRARefusal, match="conditional total bound"):
        read_lra_product(product)
    with pytest.raises(ValueError):
        _render(tmp_path, product, geometry_fixture(product, request))


def test_declaration_rejects_missing_evidence_or_precision_mismatch(tmp_path: Path):
    product, _, _ = product_with_means(
        tmp_path, ["50.001", "49.999", "0"], axis=declaration()
    )
    with pytest.raises(LRARefusal, match="declared decimal precision"):
        read_lra_product(product)


@pytest.mark.parametrize(
    "change",
    [
        {"taxonomy_evidence_id": "decision"},
        {"decision_evidence_id": "absent"},
        {"mean_decimal_places": 2.0},
        {"mean_decimal_places": True},
        {"schema_version": "regional-cover-axis.v9"},
        {"whole_basis": "invented"},
    ],
)
def test_reader_refuses_invalid_axis_declarations(tmp_path: Path, change: dict):
    product, _, _ = product_with_means(
        tmp_path, ["30.00", "30.00", "40.00"], axis=declaration(**change)
    )
    with pytest.raises(LRARefusal):
        read_lra_product(product)


@pytest.mark.parametrize(
    "change",
    [
        {"mean_population": "unverified"},
        {"replicate_values": "unverified"},
        {"whole_basis": "unverified"},
        {"relationship": "unresolved"},
    ],
)
def test_unverified_axis_cannot_authorize_a_total_bound(tmp_path: Path, change: dict):
    product, request, _ = product_with_means(
        tmp_path, ["99.00"] * 3, axis=declaration(**change)
    )
    read_lra_product(product)
    report = _render(tmp_path, product, geometry_fixture(product, request))
    rows = json.loads((report.directory / "model-estimates.json").read_bytes())
    assert {row["regional_cover_axis"]["status"] for row in rows} == {"unqualified"}


def test_exclusive_axis_checks_observed_upper_bound_without_filling_missing(
    tmp_path: Path,
):
    product, _, _ = product_with_means(
        tmp_path, ["60.00", "50.00", ""], axis=declaration(coverage="partial")
    )
    with pytest.raises(LRARefusal, match="conditional total bound"):
        read_lra_product(product)


def test_request_validation_binds_axis_evidence_roles_and_bytes(tmp_path: Path):
    from bijux_pollenomics.analysis.lra.inputs.validation import validate_request

    _, request, _ = product_with_means(
        tmp_path, ["30.00", "30.00", "40.00"], axis=declaration()
    )
    validated = validate_request(request, input_root=tmp_path / "inputs")
    assert (
        validated.payload()["regional_cover_axis"]["decision_evidence_id"] == "decision"
    )
    (tmp_path / "inputs/decision.txt").write_text("changed", encoding="utf-8")
    with pytest.raises(LRARefusal):
        validate_request(request, input_root=tmp_path / "inputs")


def test_axis_csv_and_json_preserve_same_unqualified_posture(tmp_path: Path):
    product, request, _ = product_with_means(
        tmp_path, ["99.00"] * 3, axis=declaration(relationship="overlapping")
    )
    report = _render(tmp_path, product, geometry_fixture(product, request))
    with (report.directory / "model-estimates.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    mean = next(
        row for row in rows if row["taxon"] == "Alnus" and row["statistic"] == "mean"
    )
    assert json.loads(mean["regional_cover_axis"])["status"] == "unqualified"
    assert mean["native_value"] == "99.00"


def test_axis_posture_survives_native_python_and_browser_selection(tmp_path: Path):
    from bijux_pollenomics.reporting.map_document.native_lra import select_native_rows

    from tests.unit.reporting.map_document.lra_products.support import (
        run_controller,
        selection_fixture,
    )

    product, request = product_fixture(tmp_path)
    request["regional_cover_axis"] = declaration(relationship="unresolved")
    rebind(product, request)
    report = _render(tmp_path, product, geometry_fixture(product, request))
    view = json.loads((report.directory / "native-view.json").read_bytes())
    selection = selection_fixture(view)
    interval = request["temporal_matching"]["bins"][0]
    context = {
        "time_window_bp": [interval["younger_bp"], interval["older_bp"]],
        "active_layer_keys": sorted(site["layer_key"] for site in view["sites"]),
    }
    expected = select_native_rows(view, selection, context)
    observed = run_controller(
        view,
        "console.log(JSON.stringify(await controller.exportSelection()));",
        context=context,
    )
    assert observed["payload"]["rows"] == expected["rows"]
    assert {
        row["regional_cover_axis"]["status"]
        for row in observed["payload"]["rows"]
        if row["role"] == "regional"
    } == {"unqualified"}
    assert all(
        row["regional_cover_axis"] is None
        for row in observed["payload"]["rows"]
        if row["role"] == "local"
    )


def test_projection_qualifies_axis_once_without_sharing_mutable_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from bijux_pollenomics.reporting.lra_products import tables as table_owner

    product, request = product_fixture(tmp_path)
    request["regional_cover_axis"] = declaration(relationship="unresolved")
    rebind(product, request)
    files = {
        path.relative_to(product).as_posix(): path.read_bytes()
        for path in product.rglob("*")
        if path.is_file()
    }
    calls = 0
    original = table_owner.regional_axis_posture

    def track(payload):
        nonlocal calls
        calls += 1
        return original(payload)

    monkeypatch.setattr(table_owner, "regional_axis_posture", track)
    rows = table_owner.model_rows(
        table_owner.numerical_tables(files), request, request_sha256="0" * 64
    )
    regional = [row for row in rows if row["role"] == "regional"]
    assert calls == 1 and len(regional) > 1
    regional[0]["regional_cover_axis"]["declaration"]["relationship"] = "changed"
    assert (
        regional[1]["regional_cover_axis"]["declaration"]["relationship"]
        == "unresolved"
    )
