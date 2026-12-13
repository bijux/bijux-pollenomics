"""Source-bound and exhaustive binary-completion controls."""

from itertools import product
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.lra_validation.deepest_pollen import (
    deepest_possibilities,
    retained_depth_diagnostics,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
REPORT = ROOT / "docs/report/propagation/source-first-observed/report.json"
SHA = "9d399326f4c9a476df31a062a7f97aeb9f97570dbbf0477449e29d840c75cb45"


def test_retained_deepest_candidates_and_refusals() -> None:
    raw = REPORT.read_bytes()
    report = json.loads(raw)
    results = retained_depth_diagnostics(raw, SHA)
    assert [
        (site, len(results[f"neotoma:site:{site}"])) for site in ("12", "3009")
    ] == [("12", 58), ("3009", 70)]
    for site, expected_total, fixed in (("12", 1854, 14), ("3009", 658, 11)):
        values = list(results[f"neotoma:site:{site}"].values())
        assert sum(len(value.positions) for value in values) == expected_total
        assert (
            sum(
                len(value.positions) == 1 and not value.no_detection for value in values
            )
            == fixed
        )
    epilobium = next(
        attempt["variable_id"]
        for attempt in report["attempts"]
        if attempt["site_id"] == "neotoma:site:12"
        and attempt["source_reported_name"] == "Epilobium"
    )
    assert len(results["neotoma:site:12"][epilobium].positions) == 134
    assert len(report["attempts"]) == 256
    assert all(
        row["status"] == "refused"
        and row["event"] is None
        and row["estimator_invoked"] is False
        for row in report["attempts"]
    )
    with pytest.raises(ValueError, match="identity"):
        retained_depth_diagnostics(raw + b" ", SHA)


def test_all_small_completions_match_attainable_indices() -> None:
    for length in range(6):
        for states in product((None, False, True), repeat=length):
            unknowns = [i for i, value in enumerate(states) if value is None]
            for minimum in range(len(unknowns) + 1):
                for maximum in range(minimum, len(unknowns) + 1):
                    expected: set[int | None] = set()
                    for fills in product((False, True), repeat=len(unknowns)):
                        if not minimum <= sum(fills) <= maximum:
                            continue
                        filled = list(states)
                        for index, value in zip(unknowns, fills, strict=True):
                            filled[index] = value
                        expected.add(
                            next((i for i, value in enumerate(filled) if value), None)
                        )
                    actual = deepest_possibilities(
                        states,
                        minimum_unknown_positives=minimum,
                        maximum_unknown_positives=maximum,
                    )
                    assert (
                        set(actual.positions)
                        | ({None} if actual.no_detection else set())
                        == expected
                    )


def test_later_unknown_and_leading_resolution() -> None:
    initial = (None, False, None, True, None)
    before = deepest_possibilities(initial)
    assert before.positions == (0, 2, 3) and before.earlier_unknowns == (0, 2)
    assert deepest_possibilities((*initial[:-1], True)).positions == before.positions
    assert deepest_possibilities((True, *initial[1:])).positions == (0,)
    assert deepest_possibilities((False, False, False, True, None)).positions == (3,)
    assert deepest_possibilities((None, None), maximum_unknown_positives=0).no_detection
    assert not deepest_possibilities(
        (None, None), minimum_unknown_positives=1
    ).no_detection
    with pytest.raises(ValueError, match="cardinality"):
        deepest_possibilities((None,), minimum_unknown_positives=2)
    with pytest.raises(ValueError, match="States"):
        deepest_possibilities((0,))  # type: ignore[arg-type]
