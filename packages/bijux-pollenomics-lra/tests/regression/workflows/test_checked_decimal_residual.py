"""Check exact reported-decimal residuals with the compiled checker."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess

import pytest


def test_decimal_residual_inclusive_bound_and_refusals() -> None:
    selected = os.environ.get("BIJUX_LRA_DECIMAL_CHECKER")
    if selected is None:
        pytest.skip("Compiled decimal residual checker was not selected")
    checker = Path(selected)

    def check(payload: object) -> tuple[int, bytes]:
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        return result.returncode, result.stdout

    base = {"observed_den": 10000, "weight_num": 1, "weight_total": 2}
    for value in (500000, 500005, 499995):
        assert check({**base, "observed_num": value}) == (
            0,
            b"decimal-residual-accepted\n",
        )
    assert check(
        {"observed_num": 0, "observed_den": 1, "weight_num": 0, "weight_total": 1}
    ) == (0, b"decimal-residual-accepted\n")
    assert check(
        {"observed_num": 100, "observed_den": 1, "weight_num": 1, "weight_total": 1}
    ) == (0, b"decimal-residual-accepted\n")
    for value in (500006, 499994, 500010, 499990):
        assert check({**base, "observed_num": value}) == (1, b"rejected\n")
    for changed in (
        {"observed_den": 0},
        {"weight_total": 0},
        {"weight_num": 3},
        {"weight_num": True},
        {"weight_total": 3},
    ):
        assert check({**base, "observed_num": 500000, **changed}) == (1, b"rejected\n")
    assert check({"observed_num": 500000}) == (1, b"rejected\n")
