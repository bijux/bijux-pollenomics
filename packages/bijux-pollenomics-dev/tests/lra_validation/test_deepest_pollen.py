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


def test_checked_retained_and_adverse_completions() -> None:
    import os
    import subprocess

    from bijux_pollenomics_dev.lra_validation.deepest_pollen import (
        checked_deepest_possibilities,
    )

    checker = os.environ.get("BIJUX_LRA_DEEPEST_DETECTION_CHECKER")
    if checker is None:
        pytest.skip("Compiled deepest-detection checker was not selected")
    raw = REPORT.read_bytes()
    source = json.loads(raw)
    retained = retained_depth_diagnostics(raw, SHA)
    for site in source["sites"]:
        for inventory in site["feature_sample_inventories"]:
            states = tuple(
                None
                if row["observation"] is None
                else row["observation"]["source_value"] > 0
                for row in inventory["rows"]
            )
            checked = checked_deepest_possibilities(states, checker)
            outcome = retained[site["site_id"]][inventory["variable_id"]]
            assert checked.positions == outcome.positions
            assert checked.no_detection == outcome.no_detection
            assert outcome.candidate_sample_ids == tuple(
                inventory["rows"][index]["sample_id"] for index in checked.positions
            )
            assert outcome.earlier_unknown_sample_ids == tuple(
                inventory["rows"][index]["sample_id"]
                for index in checked.earlier_unknowns
            )
    for states in ((None, False, None, True, None), (False, False), (None, None), ()):
        assert checked_deepest_possibilities(states, checker) == deepest_possibilities(
            states
        )
    request = {"values": [0, 1, 2], "expected": [2]}
    rejected = subprocess.run(
        [checker],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    assert (rejected.returncode, rejected.stdout) == (1, b"rejected\n")
    request = {"values": [3], "expected": [0]}
    rejected = subprocess.run(
        [checker],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    assert (rejected.returncode, rejected.stdout) == (1, b"rejected\n")


def test_rehashed_source_corruption_cannot_bypass_axis_or_refusals() -> None:
    from copy import deepcopy
    from hashlib import sha256

    report = json.loads(REPORT.read_bytes())

    def rejected(corrupt: dict[str, object], reason: str) -> None:
        raw = json.dumps(corrupt).encode()
        with pytest.raises(ValueError, match=reason):
            retained_depth_diagnostics(raw, sha256(raw).hexdigest())

    duplicate = deepcopy(report)
    duplicate["sites"][0]["sample_universe"][0]["source_depth"] = duplicate["sites"][0][
        "sample_universe"
    ][1]["source_depth"]
    rejected(duplicate, "depths must be unique")
    missing = deepcopy(report)
    missing["sites"][0]["feature_sample_inventories"][0]["rows"].pop()
    rejected(missing, "depth axis")
    dropped = deepcopy(report)
    dropped["attempts"].pop()
    rejected(dropped, "attempt roster")
    promoted = deepcopy(report)
    promoted["attempts"][0]["status"] = "accepted"
    rejected(promoted, "refusals")
    invalid = deepcopy(report)
    row = next(
        row
        for row in invalid["sites"][0]["feature_sample_inventories"][0]["rows"]
        if row["observation"] is not None
    )
    row["observation"]["source_value"] = -1
    rejected(invalid, "count ownership or value")
