"""Shadow the real bracketing consumer with its compiled exact checker."""

from fractions import Fraction
import json
from math import lcm
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.intcal_bracketing import (
    _parse_curve,
    load_pinned_intcal20,
)


def test_observer_output_matches_exact_linear_bracket() -> None:
    selected = os.environ.get("BIJUX_LRA_INTCAL_LINEAR_BRACKET_CHECKER")
    if selected is None:
        pytest.skip("Compiled linear bracket checker was not selected")
    checker = Path(selected)
    curve_path = os.environ.get("BIJUX_INTCAL20_CURVE")
    curve = (
        load_pinned_intcal20(Path(curve_path))
        if curve_path
        else _parse_curve(b"0 100 10\n5 120 20\n15 110 30\n", "synthetic")
    )
    points = (
        (Fraction(5000), Fraction(10005, 2), Fraction(15000))
        if curve_path
        else (Fraction(0), Fraction(5, 2), Fraction(5), Fraction(15))
    )

    def check(payload: dict[str, int]) -> bool:
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert (result.returncode, result.stdout) in (
            (0, b"accepted\n"),
            (1, b"rejected\n"),
        )
        return result.returncode == 0

    for point in points:
        actual = curve.interpolate(point)
        values = (
            actual.lower.age,
            actual.upper.age,
            actual.age,
            actual.lower.mean,
            actual.upper.mean,
            actual.mean,
            actual.lower.uncertainty,
            actual.upper.uncertainty,
            actual.uncertainty,
        )
        scale = lcm(*(value.denominator for value in values))
        names = (
            "lower",
            "upper",
            "point",
            "meanLower",
            "meanUpper",
            "meanOut",
            "sigmaLower",
            "sigmaUpper",
            "sigmaOut",
        )
        payload = {
            name: int(value * scale) for name, value in zip(names, values, strict=True)
        }
        assert check(payload)
        assert not check({**payload, "meanOut": payload["meanOut"] + 1})
        assert not check({**payload, "sigmaOut": payload["sigmaOut"] + 1})
        assert not check({**payload, "point": payload["upper"] + 1})
