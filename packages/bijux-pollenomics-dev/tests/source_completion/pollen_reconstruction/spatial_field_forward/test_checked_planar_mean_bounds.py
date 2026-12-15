"""Exercise certified conditional planar mean bounds and refusal controls."""

from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.radial_anchor_geometry import (
    checked_planar_mean_bounds,
)
from bijux_pollenomics_lra.dispersal.two_anchor_receiver import (
    two_anchor_inverse_square_angular_mean,
)


def test_checked_planar_mean_bounds() -> None:
    paths = [
        os.environ.get(name)
        for name in (
            "BIJUX_LRA_RADIAL_ROOT_CHECKER",
            "BIJUX_LRA_RADIAL_GEOMETRY_CHECKER",
            "BIJUX_LRA_RADIAL_FIELD_CHECKER",
        )
    ]
    if any(path is None for path in paths):
        pytest.skip("governed planar mean checkers were not selected")
    root, geometry, field = (Path(path) for path in paths if path is not None)
    first, second = checked_planar_mean_bounds(
        (1, 0), (2, 0), 0, 2, 100, root, geometry, field
    )
    assert first == Fraction(1, 2) + Fraction(1, 6) * (1 + Fraction(400, 501))
    assert second == Fraction(1, 2) + Fraction(1, 6) * (1 - Fraction(400, 501))
    assert first > second
    reverse_first, reverse_second = checked_planar_mean_bounds(
        (2, 0), (1, 0), 0, 2, 100, root, geometry, field
    )
    assert reverse_first == 1 - first
    assert reverse_second == 1 - second
    assert reverse_first < reverse_second
    equal_first, equal_second = checked_planar_mean_bounds(
        (1, 0), (0, 1), 0, 1, 100, root, geometry, field
    )
    assert equal_first == equal_second == Fraction(1, 2)
    # Floating evaluation is an independent control, not a proof of real roots.
    assert float(first) <= two_anchor_inverse_square_angular_mean(0, (1, 0), (2, 0))
    assert two_anchor_inverse_square_angular_mean(2, (1, 0), (2, 0)) <= float(second)
    # Interior rational values exercise the universal enclosure claim directly.
    root_value = Fraction(1001, 200)
    conditional_first = Fraction(1, 2) + Fraction(1, 6) * (1 + 4 / root_value)
    conditional_second = Fraction(1, 2) + Fraction(1, 6) * (1 - 4 / root_value)
    assert conditional_first >= first > second >= conditional_second
    request = {
        "ax": 1,
        "ay": 0,
        "bx": 2,
        "by_": 0,
        "r1": 0,
        "r2": 2,
        "scale": 100,
        "lo1": 500,
        "hi1": 501,
        "lo2": 500,
        "hi2": 501,
        "un": -400,
        "ud": 501,
        "ln": 400,
        "ld": 501,
        "p1": first.numerator,
        "q1": first.denominator,
        "p2": second.numerator,
        "q2": second.denominator,
    }
    for changed in ({"p1": first.numerator + 1}, {"q2": 0}, {"ax": 2}, {"lo1": 499}):
        result = subprocess.run(
            [str(field)],
            input=json.dumps(request | changed).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        assert result.returncode != 0 and result.stdout == b"rejected\n"
