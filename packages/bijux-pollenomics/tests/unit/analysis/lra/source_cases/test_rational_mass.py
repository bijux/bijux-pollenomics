"""Keep caller-declared source-case masses exact across admission and output."""

from fractions import Fraction
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.source_cases.results import design_summaries
from bijux_pollenomics.analysis.lra.uncertainty.contracts import mass


def _cases(denominator: int) -> list[dict[str, Any]]:
    return [
        {
            "case_id": name,
            "status": "success",
            "mass": str(weight),
            "coordinates": [{"role": "regional", "unit": "fraction"}],
            "raw_values": [value],
            "adjusted_values": [value],
        }
        for name, weight, value in (
            ("a", Fraction(1, denominator), 0.0),
            ("b", Fraction(denominator - 1, denominator), 1.0),
        )
    ]


def test_source_case_bound_is_independent_of_joint_bound() -> None:
    denominator = 2**53 - 1
    result = design_summaries(_cases(denominator), weighted=True)
    for summary in result.values():
        assert summary["successful_mass"] == {"numerator": 1, "denominator": 1}
        assert summary["mean"] == [float(Fraction(denominator - 1, denominator))]
    with pytest.raises(LRARefusal):
        design_summaries(_cases(2**53), weighted=True)
    with pytest.raises(LRARefusal):
        mass({"numerator": 1, "denominator": 1_000_000_007})
    with pytest.raises(LRARefusal):
        design_summaries(_cases(1_000_000_007), weighted=True, legacy=True)


def test_incomplete_design_retains_exact_failed_mass() -> None:
    cases = _cases(1_000_000_007)
    cases[0]["status"] = "refused"
    for summary in design_summaries(cases, weighted=True).values():
        assert summary["failed_mass"] == {"numerator": 1, "denominator": 1_000_000_007}
        assert summary["mean"] is None and summary["population_covariance"] is None


@pytest.mark.skipif(
    find_spec("bijux_pollenomics_lra") is None, reason="LRA engine required"
)
def test_admitted_large_mass_runs_and_reopens(tmp_path: Path) -> None:
    support = import_module("tests.unit.analysis.lra.source_cases.support")
    api: Any = import_module("bijux_pollenomics.analysis.lra.source_cases.api")
    source = tmp_path / "inputs"
    _, plan = support.fixture(source)
    plan["design"]["law_ref"] = support.store(
        source,
        "law.json",
        {
            "schema_version": "lra-caller-design-law.v1",
            "scope": "caller_declared_conditional_design",
            "statement": "Synthetic design, not empirical uncertainty",
            "masses": [
                {"case_id": "nominal", "numerator": 1, "denominator": 1_000_000_007},
                {
                    "case_id": "comparison",
                    "numerator": 1_000_000_006,
                    "denominator": 1_000_000_007,
                },
            ],
        },
    )
    product = api.run_source_lra_cases(
        api.SourceCasePlan.from_dict(plan),
        input_root=source,
        destination=tmp_path / "product",
    )
    reopened = api.read_source_lra_cases(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    ).manifest()
    assert reopened["schema_version"] == "lra-source-case-product.v2"
    assert {row["mass"] for row in reopened["cases"]} == {
        "1/1000000007",
        "1000000006/1000000007",
    }
    assert reopened["summaries"]["raw"]["successful_mass"] == {
        "numerator": 1,
        "denominator": 1,
    }
    values = {row["case_id"]: row["raw_values"][0] for row in reopened["cases"]}
    expected = float(
        (
            Fraction.from_float(values["nominal"])
            + 1_000_000_006 * Fraction.from_float(values["comparison"])
        )
        / 1_000_000_007
    )
    assert reopened["summaries"]["raw"]["mean"][0] == pytest.approx(expected, abs=1e-15)


def test_joint_plan_still_refuses_source_case_only_mass(tmp_path: Path) -> None:
    """The wider source-case contract must not widen the joint-law profile."""
    from bijux_pollenomics.analysis.lra.uncertainty.api import JointLRAPlan

    support = import_module("tests.unit.analysis.lra.uncertainty.test_contracts")
    _, plan = support.fixture(tmp_path / "source")
    plan["realizations"][0]["mass"] = {
        "numerator": 1,
        "denominator": 1_000_000_007,
    }
    with pytest.raises(LRARefusal, match="bounded positive integer"):
        JointLRAPlan.from_dict(plan)
