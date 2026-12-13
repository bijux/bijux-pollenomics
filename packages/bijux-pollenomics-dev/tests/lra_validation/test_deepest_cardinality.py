"""Governed conditional positive-count controls on deepest detections."""

from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.lra_validation.deepest_pollen import (
    checked_bounded_deepest_possibilities,
    deepest_possibilities,
    retained_depth_diagnostics,
)


def checker_path(selected: str | None) -> str:
    if selected is None:
        pytest.skip("Compiled deepest-cardinality checker was not selected")
    return selected


def test_counted_bounds_match_all_small_completions() -> None:
    checker = checker_path(os.environ.get("BIJUX_LRA_DEEPEST_CARDINALITY_CHECKER"))
    samples = (
        (None, None, True, None),
        (False, None, None, None),
        (True, None, None),
        (None, False, None, True, None),
        (None, None),
        (),
    )
    for states in samples:
        indexes = [i for i, state in enumerate(states) if state is None]
        for minimum in range(len(indexes) + 1):
            for maximum in range(minimum, len(indexes) + 1):
                outcomes = set()
                for fills in product((False, True), repeat=len(indexes)):
                    if not minimum <= sum(fills) <= maximum:
                        continue
                    filled = list(states)
                    for index, positive in zip(indexes, fills, strict=True):
                        filled[index] = positive
                    outcomes.add(
                        next((i for i, state in enumerate(filled) if state), None)
                    )
                result = checked_bounded_deepest_possibilities(
                    states,
                    checker,
                    minimum_unknown_positives=minimum,
                    maximum_unknown_positives=maximum,
                )
                assert (
                    set(result.positions) | ({None} if result.no_detection else set())
                    == outcomes
                )
    assert deepest_possibilities((None, None, True)).positions == (0, 1, 2)
    assert checked_bounded_deepest_possibilities(
        (None, None, True), checker, maximum_unknown_positives=0
    ).positions == (2,)


def test_counted_checker_rejects_forged_or_impossible_inputs() -> None:
    checker = checker_path(os.environ.get("BIJUX_LRA_DEEPEST_CARDINALITY_CHECKER"))
    request = {"values": [0, 0, 2], "minimum": 0, "maximum": 0, "expected": [2]}

    def execute(payload: dict[str, object]) -> tuple[int, bytes]:
        result = subprocess.run(
            [checker],
            input=json.dumps(payload).encode(),
            capture_output=True,
            check=False,
            timeout=30,
        )
        return result.returncode, result.stdout

    assert execute(request) == (0, b"accepted\n")
    for corrupt in (
        {**request, "expected": [0, 2]},
        {**request, "expected": [2, 2]},
        {**request, "maximum": 3},
        {**request, "minimum": 1},
        {**request, "values": [3, 0, 2]},
        {"values": [0] * 201, "minimum": 0, "maximum": 0, "expected": [201]},
    ):
        assert execute(corrupt) == (1, b"rejected\n")
    with pytest.raises(ValueError, match="cardinality"):
        checked_bounded_deepest_possibilities(
            (None,), checker, minimum_unknown_positives=2
        )


def test_retained_135_cell_series_with_hypothetical_count() -> None:
    checker = checker_path(os.environ.get("BIJUX_LRA_DEEPEST_CARDINALITY_CHECKER"))
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    raw = (
        root / "docs/report/propagation/source-first-observed/report.json"
    ).read_bytes()
    assert sha256(raw).hexdigest() == (
        "9d399326f4c9a476df31a062a7f97aeb9f97570dbbf0477449e29d840c75cb45"
    )
    report = json.loads(raw)
    site = next(
        site for site in report["sites"] if site["site_id"] == "neotoma:site:12"
    )
    row = next(
        item
        for item in site["feature_sample_inventories"]
        if len(item["rows"]) == 135 and item["rows"][0]["observation"] is None
    )
    states = tuple(
        None if item["observation"] is None else item["observation"]["source_value"] > 0
        for item in row["rows"]
    )
    # This is an explicit hypothetical assumption, not a retained source total.
    result = checked_bounded_deepest_possibilities(
        states, checker, maximum_unknown_positives=0
    )
    assert result == deepest_possibilities(states, maximum_unknown_positives=0)
    # The maintained source consumer validates identity, ordering and refusals.
    source_result = retained_depth_diagnostics(raw, sha256(raw).hexdigest())[
        site["site_id"]
    ][row["variable_id"]]
    unrestricted = checked_bounded_deepest_possibilities(states, checker)
    assert unrestricted == deepest_possibilities(states)
    assert unrestricted.positions == source_result.positions
    assert unrestricted.no_detection == source_result.no_detection
    exact_one = checked_bounded_deepest_possibilities(
        states, checker, minimum_unknown_positives=1, maximum_unknown_positives=1
    )
    assert exact_one == deepest_possibilities(
        states, minimum_unknown_positives=1, maximum_unknown_positives=1
    )
