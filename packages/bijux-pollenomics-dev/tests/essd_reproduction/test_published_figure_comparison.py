"""Keep a conditional source-figure comparison tied to retained rows."""

from copy import deepcopy
import csv
from fractions import Fraction
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.essd_reproduction.published_figure_comparison import check

ROOT = Path(__file__).resolve().parents[4]
SOURCE = ROOT / "reports/science/vegetation-reference/southern-sweden-figure"


def _data() -> tuple[list[dict[str, str]], dict[str, object]]:
    with (SOURCE / "printed-labels.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    return rows, json.loads((SOURCE / "report.json").read_text())


def test_retained_report_and_conditional_separation() -> None:
    rows, report = _data()
    result = check(rows, report)
    assert result["means"] == {"pollen": Fraction(52, 3), "reveals": Fraction(46, 9)}
    assert result["bounds"] == {
        "pollen": (Fraction(49, 3), Fraction(55, 3)),
        "reveals": (Fraction(37, 9), Fraction(55, 9)),
    }
    assert result["ordering_separated"]
    for method, lo, hi in (
        ("reveals", "4.111", "6.112"),
        ("pollen", "16.333", "18.334"),
    ):
        lower, upper = result["bounds"][method]
        assert Fraction(lo) <= lower <= upper <= Fraction(hi)
    account = (ROOT / "reports/science/vegetation-reference.md").read_text()
    assert "4.111–6.112" in account and "16.333–18.334" in account


@pytest.mark.parametrize(
    "mutation",
    ["missing", "duplicate", "observation", "fraction", "nan", "source", "denominator"],
)
def test_mismatched_or_changed_inputs_are_refused(mutation: str) -> None:
    rows, report = _data()
    rows, report = deepcopy(rows), deepcopy(report)
    if mutation == "missing":
        rows.pop()
    elif mutation == "duplicate":
        rows[-1] = rows[0]
    elif mutation == "observation":
        rows[0]["observed_vegetation_percent"] = "14"
    elif mutation == "fraction":
        rows[0]["pollen_percent"] = "0.03"
    elif mutation == "source":
        report["source_pdf_sha256"] = "changed"
    elif mutation == "nan":
        report["pooled_named_subset_pollen_mae_pp"] = float("nan")
    else:
        report["matched_named_taxa"] = 10
    with pytest.raises(ValueError):
        check(rows, report)


def _zero_one_errors() -> tuple[list[dict[str, str]], dict[str, Any]]:
    """Use an explicitly controlled panel, distinct from actual printed values."""
    rows, source = _data()
    report = cast(dict[str, Any], deepcopy(source))
    for row in rows:
        row.update(
            observed_vegetation_percent="0",
            pollen_percent="1",
            reveals_percent="0",
            pollen_absolute_error_pp="1",
            reveals_absolute_error_pp="0",
        )
    report["pooled_named_subset_pollen_mae_pp"] = 1
    report["pooled_named_subset_reveals_mae_pp"] = 0
    for subset in report["regional_subsets"]:
        subset["pollen_mean_absolute_error_pp"] = 1
        subset["reveals_mean_absolute_error_pp"] = 0
    return rows, report


def test_controlled_numeric_zero_and_one_errors_remain_valid() -> None:
    rows, report = _zero_one_errors()
    assert check(rows, report)["means"] == {"pollen": 1, "reveals": 0}


@pytest.mark.parametrize("method,value", [("pollen", True), ("reveals", False)])
@pytest.mark.parametrize("scope", ["pooled", "Skåne", "Småland"])
def test_boolean_saved_error_refuses_even_when_arithmetically_equal(
    method: str, value: bool, scope: str
) -> None:
    rows, report = _zero_one_errors()
    if scope == "pooled":
        report[f"pooled_named_subset_{method}_mae_pp"] = value
    else:
        subset = next(s for s in report["regional_subsets"] if s["region"] == scope)
        subset[f"{method}_mean_absolute_error_pp"] = value
    with pytest.raises(ValueError, match="mean differs"):
        check(rows, report)
