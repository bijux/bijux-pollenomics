"""Preserve finite-law support and verify versioned product compatibility."""

from fractions import Fraction
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.uncertainty.statistics import summaries


def test_positive_variance_below_binary64_is_explicitly_unresolved() -> None:
    rows = [
        {
            "bin_id": "b",
            "status": "success",
            "mass": {"numerator": 1, "denominator": 2},
            "coordinates": [{"unit": "fraction"}],
            "values": [v],
        }
        for v in (1e-200, 2e-200)
    ]
    result = summaries(rows, ["b"])["b"]
    assert result["mean"] == [1.5e-200]
    assert result["population_covariance"] == [[None]]
    assert result["covariance_precision"] == "some_entries_numerically_unresolved"
    assert result["successful_mass"] == {"numerator": 1, "denominator": 1}


def test_true_zero_and_representable_tiny_variance_remain_numbers() -> None:
    rows = [
        {
            "bin_id": "b",
            "status": "success",
            "mass": {"numerator": 1, "denominator": 2},
            "coordinates": [{}, {}],
            "values": [v, 3.0],
        }
        for v in (1e-161, 2e-161)
    ]
    result = summaries(rows, ["b"])["b"]
    assert result["population_covariance"][0][0] > 0
    assert result["population_covariance"][1][1] == 0
    assert "covariance_precision" not in result


@pytest.mark.parametrize("reverse", [False, True])
def test_adjacent_closed_compositions_preserve_the_covariance_null_direction(
    reverse: bool,
) -> None:
    spacing = 2.0**-53
    vectors = [[0.5, 0.5], [0.5 + spacing, 0.5 - spacing]]
    assert all(sum(map(Fraction, values)) == 1 for values in vectors)
    if reverse:
        vectors.reverse()
    rows = [
        {
            "bin_id": "b",
            "status": "success",
            "mass": {"numerator": 1, "denominator": 2},
            "coordinates": [{}, {}],
            "values": values,
        }
        for values in vectors
    ]
    exact_variance = float(Fraction(spacing) ** 2 / 4)
    covariance = summaries(rows, ["b"])["b"]["population_covariance"]
    assert covariance == [
        [exact_variance, -exact_variance],
        [-exact_variance, exact_variance],
    ]
    assert list(map(sum, covariance)) == [0.0, 0.0]


def test_exact_cancellation_and_budget_exhaustion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics.analysis.lra.uncertainty import statistics

    rows = [
        {
            "bin_id": "b",
            "status": "success",
            "mass": {"numerator": 1, "denominator": 3},
            "coordinates": [{}, {}],
            "values": list(values),
        }
        for values in ((0.0, 0.5), (0.25, 0.0), (0.5, 0.5))
    ]
    exact = statistics.summaries(rows, ["b"])["b"]
    assert exact["population_covariance"][0][1] == 0
    assert "covariance_precision" not in exact
    monkeypatch.setattr(statistics, "EXACT_ZERO_WORK_BUDGET", 0)
    limited = statistics.summaries(rows, ["b"])["b"]
    assert limited["population_covariance"][0][1] is None
    assert limited["population_covariance"][1][0] is None
    assert limited["covariance_precision"] == "some_entries_numerically_unresolved"


def test_constant_and_unrepresentable_mean_preserve_support() -> None:
    rows = [
        {
            "bin_id": "b",
            "status": "success",
            "mass": {"numerator": n, "denominator": 10},
            "coordinates": [{}],
            "values": [0.01],
        }
        for n in (1, 2, 7)
    ]
    result = summaries(rows, ["b"])["b"]
    assert result["mean"] == [0.01]
    assert result["population_covariance"] == [[0.0]]
    for row, num, val in zip(rows[:2], (1, 999999999), (5e-324, 0.0), strict=True):
        row["mass"] = {"numerator": num, "denominator": 1000000000}
        row["values"] = [val]
    result = summaries(rows[:2], ["b"])["b"]
    assert result["mean"] == [None]
    assert result["population_covariance"] == [[None]]
    assert result["mean_precision"] == "some_entries_numerically_unresolved"


def test_child_reader_refuses_lost_nonzero_values(tmp_path: Path) -> None:
    from bijux_pollenomics.analysis.lra.uncertainty.statistics import child_values

    regional = tmp_path / "numerical/regional_reveals"
    local = tmp_path / "numerical/local_love"
    regional.mkdir(parents=True)
    local.mkdir(parents=True)
    (local / "cover_mean.csv").write_text("index,T\n100,0.5\n")
    for value in ("1e-400", "5e-324"):
        (regional / "reconstruction.csv").write_text(f"index,T.mean\n0,{value}\n")
        with pytest.raises(ValueError, match="support"):
            child_values(tmp_path, {"taxa": ["T"]})


def test_legacy_numeric_oracle_is_frozen() -> None:
    """Historical receipts retain their original binary64 arithmetic."""
    from bijux_pollenomics.analysis.lra.uncertainty.legacy_statistics import (
        summaries as old_summaries,
    )

    rows = [
        {
            "bin_id": "b",
            "status": "success",
            "mass": {"numerator": n, "denominator": 10},
            "coordinates": [{}],
            "values": [0.01],
        }
        for n in (1, 2, 7)
    ]
    result = old_summaries(rows, ["b"])["b"]
    assert result["mean"] == [0.009999999999999998]
    assert result["population_covariance"] == [[3.009265538105056e-36]]
    assert result["summary_profile"] == "supplied-finite-law-population-moments-v1"


def test_legacy_reader_preserves_original_percent_conversion(tmp_path: Path) -> None:
    from bijux_pollenomics.analysis.lra.uncertainty.legacy_statistics import (
        child_values,
    )

    regional = tmp_path / "numerical/regional_reveals"
    local = tmp_path / "numerical/local_love"
    regional.mkdir(parents=True)
    local.mkdir(parents=True)
    (regional / "reconstruction.csv").write_text("index,T.mean\n0,5e-324\n")
    (local / "cover_mean.csv").write_text("index,T\n100,-0.5\n")
    _, values = child_values(tmp_path, {"taxa": ["T"]})
    assert values == [0.0, -0.5]


def test_weighted_source_case_preserves_unresolved_variance() -> None:
    from bijux_pollenomics.analysis.lra.source_cases.results import design_summaries

    rows = [
        {
            "case_id": str(i),
            "status": "success",
            "mass": "1/2",
            "coordinates": [{}, {}],
            "raw_values": [v, 1.0],
            "adjusted_values": [v, 1.0],
        }
        for i, v in enumerate((1e-200, 2e-200))
    ]
    for value in design_summaries(rows, weighted=True).values():
        assert value["population_covariance"][0][0] is None
        assert value["covariance_precision"] == "some_entries_numerically_unresolved"


def test_source_case_child_refuses_lost_support(tmp_path: Path) -> None:
    from bijux_pollenomics.analysis.lra.source_cases.results import child_vectors

    regional = tmp_path / "numerical/regional_reveals"
    local = tmp_path / "numerical/local_love"
    regional.mkdir(parents=True)
    local.mkdir(parents=True)
    (local / "cover_mean.csv").write_text("index,T\n100,0.5\n")
    (local / "aux_raw_cover_mean.csv").write_text("index,T\n100,-0.5\n")
    request = {"taxa": ["T"], "configuration": {"love": {"max_ring": 1}}}
    for value in ("1e-400", "5e-324"):
        (regional / "reconstruction.csv").write_text(f"index,T.mean\n0,{value}\n")
        with pytest.raises(ValueError, match="support"):
            child_vectors(tmp_path, request, max_bytes=4096)
    (regional / "reconstruction.csv").write_text("index,T.mean\n0,1\n")
    result = child_vectors(tmp_path, request, max_bytes=4096)
    assert result["raw_values"] == [0.01, -0.5]
    assert result["adjusted_values"] == [0.01, 0.5]


@pytest.mark.skipif(
    find_spec("bijux_pollenomics_lra") is None, reason="LRA engine required"
)
def test_legacy_joint_product_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.analysis.lra.uncertainty import legacy_statistics, workflow
    from bijux_pollenomics.analysis.lra.uncertainty.api import (
        JointLRAPlan,
        run_joint_lra_ensemble,
    )
    from bijux_pollenomics.analysis.lra.uncertainty.reading import (
        read_joint_lra_ensemble,
    )

    support = import_module("tests.unit.analysis.lra.uncertainty.test_contracts")
    source = tmp_path / "source"
    _, plan = support.fixture(source)
    monkeypatch.setattr(workflow, "PRODUCT_SCHEMA", "lra-joint-product.v1")
    monkeypatch.setattr(workflow, "child_values", legacy_statistics.child_values)
    monkeypatch.setattr(workflow, "summaries", legacy_statistics.summaries)
    product = run_joint_lra_ensemble(
        JointLRAPlan.from_dict(plan),
        input_root=source,
        destination=tmp_path / "product",
    )
    opened = read_joint_lra_ensemble(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    ).manifest()
    assert opened["schema_version"] == "lra-joint-product.v1"
    assert (
        opened["summaries"]["target"]["summary_profile"]
        == "supplied-finite-law-population-moments-v1"
    )


@pytest.mark.skipif(
    find_spec("bijux_pollenomics_lra") is None, reason="LRA engine required"
)
def test_legacy_source_case_product_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.analysis.lra.source_cases import workflow
    from bijux_pollenomics.analysis.lra.source_cases.results import design_summaries

    support = import_module("tests.unit.analysis.lra.source_cases.support")
    source = tmp_path / "inputs"
    _, plan = support.fixture(source)
    api: Any = import_module("bijux_pollenomics.analysis.lra.source_cases.api")
    monkeypatch.setattr(workflow, "PRODUCT_SCHEMA", "lra-source-case-product.v1")
    monkeypatch.setattr(
        workflow,
        "design_summaries",
        lambda rows, *, weighted: design_summaries(
            rows, weighted=weighted, legacy=True
        ),
    )
    product = api.run_source_lra_cases(
        api.SourceCasePlan.from_dict(plan),
        input_root=source,
        destination=tmp_path / "product",
    )
    opened = api.read_source_lra_cases(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    ).manifest()
    assert opened["schema_version"] == "lra-source-case-product.v1"
    assert (
        opened["summaries"]["raw"]["summary_profile"]
        == "caller-design-conditional-point-dispersion.v1"
    )


def test_lost_child_support_has_distinct_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    from bijux_pollenomics.analysis.lra.uncertainty import workflow

    child = tmp_path / "completed"
    (child / "numerical/regional_reveals").mkdir(parents=True)
    (child / "numerical/local_love").mkdir(parents=True)
    (child / "manifest.json").write_bytes(b"{}")
    (child / "numerical/regional_reveals/reconstruction.csv").write_text(
        "index,T.mean\n0,5e-324\n"
    )
    (child / "numerical/local_love/cover_mean.csv").write_text("index,T\n100,0.5\n")
    monkeypatch.setattr(
        workflow,
        "read_lra_product",
        lambda *_args, **_kwargs: SimpleNamespace(
            product=SimpleNamespace(scientific_content_sha256="a" * 64)
        ),
    )
    row: dict[str, Any] = {}
    workflow._completed(row, {"taxa": ["T"]}, child, tmp_path / "retained", 0)
    assert row["status"] == "refused"
    assert row["reason_code"] == "unrepresentable_child_cover"
