"""Pointwise inverse-square field certificates and domain controls."""

from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.pointwise_field import (
    checked_pointwise_anchor_fraction,
)


def test_checked_pointwise_anchor_fraction() -> None:
    binary = os.environ.get("BIJUX_LRA_POINTWISE_FIELD_CHECKER")
    if binary is None:
        pytest.skip("governed pointwise field checker was not selected")
    checker = Path(binary)
    first, second = (1, -2), (7, 4)
    assert checked_pointwise_anchor_fraction(first, second, first, 1, checker) == 1
    assert checked_pointwise_anchor_fraction(first, second, second, 1, checker) == 0
    midpoint = (first[0] + second[0], first[1] + second[1])
    assert checked_pointwise_anchor_fraction(
        first, second, midpoint, 2, checker
    ) == Fraction(1, 2)
    for point, scale in (((-13, 27), 3), ((10**35, -(10**36)), 7), ((3, 5), -4)):
        forward = checked_pointwise_anchor_fraction(
            first, second, point, scale, checker
        )
        reverse = checked_pointwise_anchor_fraction(
            second, first, point, scale, checker
        )
        assert 0 <= forward <= 1 and forward + reverse == 1
    with pytest.raises(ValueError):
        checked_pointwise_anchor_fraction(first, first, first, 1, checker)
    with pytest.raises(ValueError):
        checked_pointwise_anchor_fraction(first, second, first, 0, checker)
    valid = {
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
    for changed in ({"p": 0}, {"q": 0}, {"scale": 0}, {"bx": 1, "by_": -2}):
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(valid | changed).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        assert result.returncode != 0 and result.stdout == b"rejected\n"
