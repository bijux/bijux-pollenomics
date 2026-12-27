"""Keep the current displayed claim separate from issued checker evidence."""

from __future__ import annotations

import csv
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import runpy
from typing import Any

ROOT = Path(__file__).resolve().parents[4]
CHECKER = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/published_figure_comparison.py"
DIRECTORY = "reports/science/vegetation-reference/southern-sweden-figure"
ISSUED = Path(__file__).parent / "fixtures/southern_claim/issued-checker.py.txt"
ISSUED_SHA256 = "466c9a9dc4c080935c913110bb6fea60245f630f3549e60fbccfda0642898d8f"


def test_actual_current_claim_binds_every_current_input() -> None:
    builder = runpy.run_path(str(ROOT / "presentation/build.py"))
    actual = builder["check_southern_claim"]()
    source = runpy.run_path(str(ROOT / "configs/docs/publication/deck_build.py"))
    assert actual == {
        key: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        for key, name in source["CLAIM_INPUTS"].items()
    }


def test_current_and_issued_checkers_preserve_exact_retained_facts() -> None:
    raw = ISSUED.read_bytes()
    assert len(raw) == 4302
    assert hashlib.sha256(raw).hexdigest() == ISSUED_SHA256
    issued: dict[str, Any] = {"__name__": "issued_southern_checker"}
    exec(compile(raw, str(ISSUED), "exec"), issued)
    current = runpy.run_path(str(ROOT / CHECKER))
    rows = list(
        csv.DictReader(
            io.StringIO((ROOT / DIRECTORY / "printed-labels.csv").read_text())
        )
    )
    report = json.loads((ROOT / DIRECTORY / "report.json").read_bytes())
    expected = {
        "means": {"pollen": Fraction(52, 3), "reveals": Fraction(46, 9)},
        "bounds": {
            "pollen": (Fraction(49, 3), Fraction(55, 3)),
            "reveals": (Fraction(37, 9), Fraction(55, 9)),
        },
        "ordering_separated": True,
    }
    assert len(rows) == 9
    for checker in (issued, current):
        actual = checker["check"](rows, report)
        assert repr(actual) == repr(expected)
        assert type(actual["ordering_separated"]) is bool
        assert all(type(value) is Fraction for value in actual["means"].values())
        assert all(
            type(value) is Fraction
            for pair in actual["bounds"].values()
            for value in pair
        )
