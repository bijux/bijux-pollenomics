"""Exact radial comparison controls against the governed Lean checker."""

from dataclasses import replace
from fractions import Fraction as F
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.radial_order import (
    RadialRootPair,
    checked_radial_ratio_order,
)
from bijux_pollenomics_lra.dispersal.two_anchor_receiver import (
    two_anchor_inverse_square_angular_mean,
)


def test_checked_exact_radial_order() -> None:
    executable = os.environ.get("BIJUX_LRA_RADIAL_ORDER_CHECKER")
    if executable is None:
        pytest.skip("governed radial-order checker was not selected")
    checker = Path(executable)
    # The first case corresponds to synthetic planar anchors (1, 0) and (2, 0).
    cases = (
        (RadialRootPair(0, 2, 2, 5, 5, 9), (F(-4, 5), F(4, 5))),
        (RadialRootPair(1, 2, 0, 14, 16, 192), (F(1, 7), F(1, 2))),
        (RadialRootPair(1, 2, 5, 16, 14, 192), (F(-1, 2), F(-1, 7))),
    )
    for pair, expected in cases:
        assert checked_radial_ratio_order(pair, checker) == expected
        with pytest.raises(ValueError, match="checker refused"):
            checked_radial_ratio_order(
                replace(pair, squared_offset=pair.squared_offset + 1), checker
            )
    first = two_anchor_inverse_square_angular_mean(0, (1, 0), (2, 0))
    second = two_anchor_inverse_square_angular_mean(2, (1, 0), (2, 0))
    assert first == pytest.approx(0.8, abs=1e-12)
    assert second == pytest.approx(8 / 15, abs=1e-12)
    swapped_first = two_anchor_inverse_square_angular_mean(0, (2, 0), (1, 0))
    swapped_second = two_anchor_inverse_square_angular_mean(2, (2, 0), (1, 0))
    assert first + swapped_first == pytest.approx(1, abs=1e-12)
    assert second + swapped_second == pytest.approx(1, abs=1e-12)
    assert swapped_first < swapped_second
    valid = {
        "r1": 0,
        "r2": 2,
        "dot": 2,
        "s1": 5,
        "s2": 5,
        "k": 9,
        "n1": -4,
        "d1": 5,
        "n2": 4,
        "d2": 5,
    }
    for change in (
        {"r1": 2, "r2": 0},
        {"s1": 0},
        {"s1": 4, "s2": 4, "k": 0},
        {"n1": -3},
        {"n2": 3},
        {"d1": 0},
    ):
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(valid | change).encode(),
            capture_output=True,
            check=False,
        )
        assert result.returncode != 0 and result.stdout == b"rejected\n"
    with pytest.raises(ValueError, match="exact integers"):
        RadialRootPair(True, 2, 2, 5, 5, 9)
