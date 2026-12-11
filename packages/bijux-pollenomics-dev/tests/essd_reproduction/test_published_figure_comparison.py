"""Keep a conditional source-figure comparison tied to retained rows."""

from copy import deepcopy
import csv
from fractions import Fraction
import json
from pathlib import Path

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
