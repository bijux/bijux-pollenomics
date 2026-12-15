"""Exercise typed checker decisions without claiming verified JSON decoding."""

import json
import os
from pathlib import Path
import subprocess

import pytest


def _run(checker: Path, payload: object) -> tuple[int, bytes]:
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(payload).encode(),
        capture_output=True,
        check=False,
        timeout=15,
    )
    return result.returncode, result.stdout


def test_age_window_branch_decisions() -> None:
    selected = os.environ.get("BIJUX_LRA_AGE_CHECKER")
    if selected is None:
        pytest.skip("governed age-window checker was not selected")
    checker = Path(selected)
    base = {
        "numerator": 2700,
        "denominator": 1,
        "lower": 2700,
        "upper": 3200,
        "selected": True,
    }
    assert _run(checker, base) == (0, b"accepted\n")
    assert _run(checker, base | {"output": "branch"}) == (0, b"selected\n")
    outside = base | {"numerator": 3200, "selected": False}
    assert _run(checker, outside) == (0, b"accepted\n")
    assert _run(checker, outside | {"output": "branch"}) == (0, b"excluded\n")
    for change in (
        {"selected": False},
        {"denominator": 0},
        {"upper": 2700},
        {"output": "unknown"},
        {"output": None},
    ):
        assert _run(checker, base | change) == (1, b"rejected\n")
    result = subprocess.run(
        [str(checker)], input=b"{", capture_output=True, check=False, timeout=15
    )
    assert (result.returncode, result.stdout) == (1, b"rejected\n")


def test_finite_direction_branch_decisions() -> None:
    selected = os.environ.get("BIJUX_LRA_FINITE_DIRECTION_CHECKER")
    if selected is None:
        pytest.skip("governed finite-direction checker was not selected")
    checker = Path(selected)
    axis = ["a", "b", "c"]
    for first, second, expected in (
        ((1, 2, 2), (2, 1, 1), (0, b"increasing\n")),
        ((2, 1, 1), (1, 2, 2), (0, b"decreasing\n")),
        ((1, 2, 2), (2, 4, 4), (0, b"equal\n")),
        ((1, 3, 1), (1, 1, 3), (2, b"unsupported-mixed\n")),
    ):
        rows = [
            {"taxon": name, "first": a, "second": b, "weight": 1}
            for name, a, b in zip(axis, first, second, strict=True)
        ]
        request = {"first_axis": axis, "second_axis": axis, "focal": "a", "rows": rows}
        assert _run(checker, request) == expected
    assert _run(checker, request | {"focal": "missing"}) == (1, b"rejected\n")
