"""Exact radial-root square enclosures and refusal controls."""

from fractions import Fraction as F
import json
import math
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.radial_root_enclosure import (
    checked_radial_root_enclosure,
)


def test_checked_radial_root_enclosures() -> None:
    executable = os.environ.get("BIJUX_LRA_RADIAL_ROOT_CHECKER")
    if executable is None:
        pytest.skip("governed radial-root checker was not selected")
    checker = Path(executable)
    exact = checked_radial_root_enclosure(3, 16, 10, checker)
    assert (exact.lower_fraction, exact.upper_fraction) == (F(5), F(51, 10))
    irrational = checked_radial_root_enclosure(-2, 1, 100, checker)
    assert (irrational.lower_fraction, irrational.upper_fraction) == (
        F(223, 100),
        F(56, 25),
    )
    assert irrational.lower**2 <= 5 * irrational.scale**2 < irrational.upper**2
    assert (
        float(irrational.lower_fraction)
        < math.sqrt(5)
        < float(irrational.upper_fraction)
    )
    huge = checked_radial_root_enclosure(10**30, 1, 10**10, checker)
    radicand = (10**60 + 1) * huge.scale**2
    assert huge.lower**2 <= radicand < huge.upper**2
    valid = {"u": -2, "k": 1, "scale": 100, "lower": 223, "upper": 224}
    for changed in ({"lower": 222}, {"upper": 225}, {"scale": 0}, {"k": 0}):
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(valid | changed).encode(),
            capture_output=True,
            check=False,
        )
        assert result.returncode != 0 and result.stdout == b"rejected\n"
    for args in ((2, 0, 100), (2, 1, 0), (True, 1, 100)):
        with pytest.raises(ValueError):
            checked_radial_root_enclosure(*args, checker)
