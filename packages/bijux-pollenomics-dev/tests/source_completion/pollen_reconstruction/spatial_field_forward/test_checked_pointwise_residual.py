"""Check exact reported pointwise residuals and refuse partial certificates."""

from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.pointwise_field import (
    checked_pointwise_residual,
)


def test_checked_pointwise_residual() -> None:
    binary = os.environ.get("BIJUX_LRA_POINTWISE_FIELD_CHECKER")
    if binary is None:
        pytest.skip("governed pointwise field checker was not selected")
    checker = Path(binary)
    for observed, expected in (
        (Fraction(3, 4), Fraction(1, 4)),
        (Fraction(5, 4), Fraction(1, 4)),
        (Fraction(1), Fraction(0)),
    ):
        assert checked_pointwise_residual(
            (1, -2), (7, 4), (1, -2), 1, observed, checker
        ) == (Fraction(1), expected)
    base = {
        "ax": 1,
        "ay": -2,
        "bx": 7,
        "by_": 4,
        "x": 1,
        "y": -2,
        "scale": 1,
        "p": 1,
        "q": 1,
    }
    fields = {"observed_num": 3, "observed_den": 4, "error_num": 1, "error_den": 4}
    for payload in (
        *(base | {name: value} for name, value in fields.items()),
        base | fields | {"error_num": 2},
        base | fields | {"error_den": 0},
        base | fields | {"error_num": -1},
        base | fields | {"observed_den": 0},
    ):
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        assert result.returncode != 0 and result.stdout == b"rejected\n"
