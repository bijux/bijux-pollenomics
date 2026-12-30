"""Keep the current displayed claim separate from issued checker evidence."""

from __future__ import annotations

from copy import deepcopy
import csv
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import runpy
from typing import Any, cast

import pytest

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


def _actual_claim_receipt(manifest: dict[str, Any]) -> dict[str, Any]:
    """Call the download authority's current-byte stage without faking Git."""
    owner = runpy.run_path(str(ROOT / "configs/docs/publication/deck_build.py"))
    downloads = runpy.run_path(str(ROOT / "configs/docs/science_downloads.py"))
    return cast(
        dict[str, Any],
        owner["validate_current_claim"](ROOT, manifest, downloads["_read"]),
    )


def test_actual_committed_receipt_matches_current_claim_bytes() -> None:
    manifest = json.loads((ROOT / "reports/exports/site-downloads.json").read_bytes())
    receipt = _actual_claim_receipt(manifest)
    builder = runpy.run_path(str(ROOT / "presentation/build.py"))
    assert receipt["input_sha256"] == builder["check_southern_claim"]()
    assert type(receipt["denominator"]) is int and receipt["denominator"] == 9


@pytest.mark.parametrize("damage", ("stale_checker", "pdf", "denominator", "revision"))
def test_actual_receipt_refuses_stale_or_changed_authority(damage: str) -> None:
    manifest = json.loads((ROOT / "reports/exports/site-downloads.json").read_bytes())
    changed = deepcopy(manifest)
    receipt = changed["deck_build"]["claim_checks"]
    if damage == "stale_checker":
        receipt["input_sha256"]["checker"] = ISSUED_SHA256
        error = "Southern claim input identity differs: checker"
    else:
        key, value = {
            "pdf": ("scientific_pdf_sha256", "0" * 64),
            "denominator": ("denominator", 9.0),
            "revision": ("source_revision", "0" * 40),
        }[damage]
        receipt[key] = value
        error = "Southern claim receipt differs"
    with pytest.raises(ValueError, match=error):
        _actual_claim_receipt(changed)


@pytest.mark.parametrize(
    "mutation",
    [
        "result",
        "reader_units",
        "frame_units",
        "frame_denominator",
        "frame_scope",
        "extra_frame_claim",
    ],
)
def test_common_cover_claim_refuses_changed_evidence_or_wording(mutation: str) -> None:
    owner = runpy.run_path(str(ROOT / "configs/docs/publication/deck_build.py"))
    validate = owner["validate_common_cover_claim"]
    result_path = owner["COMMON_COVER_RESULT"]
    report_path = owner["COMMON_COVER_NOTE"]
    deck_path = "presentation/scientific-evidence.tex"

    def read(root: Path, name: str) -> bytes:
        return (root / name).read_bytes()

    identities = validate(ROOT, read)
    assert identities == {
        name: hashlib.sha256(read(ROOT, name)).hexdigest()
        for name in (result_path, report_path, deck_path)
    }
    substitutions = {
        "result": (
            result_path,
            b'"computed": 13',
            b'"computed": 14',
            "result identity",
        ),
        "reader_units": (
            report_path,
            b"0.280017 percentage points",
            b"0.280017 percent",
            "reader claim",
        ),
        "frame_units": (
            deck_path,
            b"0.280017 percentage points",
            b"0.280017 percent",
            "frame claim",
        ),
        "frame_denominator": (
            deck_path,
            b"All 13 fits converge.",
            b"All 14 fits converge.",
            "frame claim",
        ),
        "extra_frame_claim": (
            deck_path,
            b"Matched source & Samples",
            b"Matching estimates verify historical cover.\nMatched source & Samples",
            "frame claim",
        ),
        "frame_scope": (
            deck_path,
            b"Both sites enter each fit",
            b"Each site is held out in turn",
            "frame claim",
        ),
    }
    changed, before, after, error = substitutions[mutation]

    def mutate(root: Path, name: str) -> bytes:
        raw = read(root, name)
        if name == changed:
            assert raw.count(before) == 1
            return raw.replace(before, after)
        return raw

    with pytest.raises(ValueError, match=error):
        validate(ROOT, mutate)
