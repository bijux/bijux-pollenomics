"""Check represented inverse slopes for explicitly selected calibration branches."""

from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.intcal_bracketing import (
    _parse_curve,
    load_pinned_intcal20,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.inverse_calibration import (
    checked_inverse_mean_sensitivity,
)


def test_inverse_calibration_branch() -> None:
    """Bind the chosen source bracket and refuse an unsupported inverse."""
    selected = [
        os.environ.get(name)
        for name in (
            "BIJUX_LRA_ADJACENT_BRACKET_CHECKER",
            "BIJUX_LRA_INTCAL_LINEAR_BRACKET_CHECKER",
            "BIJUX_LRA_INVERSE_CALIBRATION_CHECKER",
        )
    ]
    if not all(selected):
        pytest.skip("All three compiled calibration checkers are required")
    adjacent, linear, inverse = (Path(value) for value in selected if value is not None)
    curve = _parse_curve(b"0 100 10\n5 120 20\n10 100 10\n15 100 10\n", "synthetic")
    first = checked_inverse_mean_sensitivity(
        curve, Fraction(5, 2), adjacent, linear, inverse
    )
    second = checked_inverse_mean_sensitivity(
        curve, Fraction(15, 2), adjacent, linear, inverse
    )
    assert (first.bracket.mean, first.bracket.uncertainty) == (
        second.bracket.mean,
        second.bracket.uncertainty,
    )
    assert (first.bracket.index, second.bracket.index) == (0, 1)
    assert (first.age_per_mean_unit, second.age_per_mean_unit) == (
        Fraction(1, 4),
        Fraction(-1, 4),
    )
    assert first.curve_sha256 == "synthetic"
    for point in (0, 5, 10, 15):
        with pytest.raises(ValueError, match="interior branch"):
            checked_inverse_mean_sensitivity(curve, point, adjacent, linear, inverse)
    with pytest.raises(ValueError, match="nonzero mean slope"):
        checked_inverse_mean_sensitivity(
            curve, Fraction(25, 2), adjacent, linear, inverse
        )
    with pytest.raises(ValueError, match="outside"):
        checked_inverse_mean_sensitivity(curve, -1, adjacent, linear, inverse)
    source = os.environ.get("BIJUX_INTCAL20_CURVE")
    if source:
        pinned = load_pinned_intcal20(Path(source))
        left, right = next(
            (a, b)
            for a, b in zip(pinned.rows, pinned.rows[1:], strict=False)
            if a.mean != b.mean
        )
        result = checked_inverse_mean_sensitivity(
            pinned, (left.age + right.age) / 2, adjacent, linear, inverse
        )
        assert result.curve_sha256 == pinned.sha256
        assert result.age_per_mean_unit == (right.age - left.age) / (
            right.mean - left.mean
        )
    base = {
        "lower": 0,
        "upper": 10,
        "point": 5,
        "meanLower": 200,
        "meanUpper": 240,
        "meanOut": 220,
        "sigmaLower": 20,
        "sigmaUpper": 40,
        "sigmaOut": 30,
        "numerator": 1,
        "denominator": 4,
    }
    accepted = subprocess.run(
        [str(inverse)],
        input=json.dumps(base).encode(),
        capture_output=True,
        check=False,
    )
    assert (accepted.returncode, accepted.stdout) == (0, b"inverse-branch-accepted\n")
    for bad in (
        {**base, "numerator": 2},
        {**base, "denominator": 0},
        {**base, "point": 0},
        {**base, "meanUpper": 200},
        {key: value for key, value in base.items() if key != "numerator"},
    ):
        refused = subprocess.run(
            [str(inverse)],
            input=json.dumps(bad).encode(),
            capture_output=True,
            check=False,
        )
        assert refused.returncode != 0
