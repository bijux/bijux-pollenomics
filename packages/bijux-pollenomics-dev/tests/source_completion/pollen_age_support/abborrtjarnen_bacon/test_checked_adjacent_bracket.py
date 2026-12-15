"""Check actual observer selections against represented adjacent knots."""

from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.checked_adjacent_bracket import (
    checked_interpolate,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.intcal_bracketing import (
    BracketedValue,
    _IntCalCurve,
    _parse_curve,
    load_pinned_intcal20,
)


def test_checked_adjacent_brackets(monkeypatch: pytest.MonkeyPatch) -> None:
    selected = os.environ.get("BIJUX_LRA_ADJACENT_BRACKET_CHECKER")
    if not selected:
        pytest.skip("Compiled adjacent bracket checker was not selected")
    checker = Path(selected)
    source = os.environ.get("BIJUX_INTCAL20_CURVE")
    curve = (
        load_pinned_intcal20(Path(source))
        if source
        else _parse_curve(b"0 100 10\n5 120 20\n15 110 30\n", "synthetic")
    )
    points = (
        (Fraction(5000), Fraction(10005, 2), Fraction(15000))
        if source
        else (Fraction(0), Fraction(5, 2), Fraction(5), Fraction(15))
    )
    for point in points:
        assert checked_interpolate(curve, point, checker) == curve.interpolate(point)
    with pytest.raises(ValueError, match="outside"):
        checked_interpolate(curve, curve.rows[0].age - 1, checker)

    synthetic = _parse_curve(b"0 100 10\n5 120 20\n15 110 30\n", "synthetic")
    true_interpolate = _IntCalCurve.interpolate

    def changed_point(self: _IntCalCurve, age: Fraction | int) -> BracketedValue:
        return replace(true_interpolate(self, age), age=Fraction(3))

    monkeypatch.setattr(_IntCalCurve, "interpolate", changed_point)
    with pytest.raises(ValueError, match="requested age"):
        checked_interpolate(synthetic, Fraction(2), checker)

    def fractional_bound(self: _IntCalCurve, age: Fraction | int) -> BracketedValue:
        original = true_interpolate(self, age)
        return replace(original, lower=replace(original.lower, age=Fraction(1, 2)))

    monkeypatch.setattr(_IntCalCurve, "interpolate", fractional_bound)
    with pytest.raises(ValueError, match="source curve"):
        checked_interpolate(synthetic, Fraction(2), checker)

    def changed_uncertainty(self: _IntCalCurve, age: Fraction | int) -> BracketedValue:
        original = true_interpolate(self, age)
        return replace(
            original,
            lower=replace(original.lower, uncertainty=original.lower.uncertainty + 1),
        )

    monkeypatch.setattr(_IntCalCurve, "interpolate", changed_uncertainty)
    with pytest.raises(ValueError, match="source curve"):
        checked_interpolate(synthetic, Fraction(2), checker)

    def skipped(self: _IntCalCurve, age: Fraction | int) -> BracketedValue:
        original = true_interpolate(self, age)
        return replace(original, upper=self.rows[2])

    monkeypatch.setattr(_IntCalCurve, "interpolate", skipped)
    with pytest.raises(ValueError, match="source curve"):
        checked_interpolate(synthetic, Fraction(2), checker)
    monkeypatch.setattr(_IntCalCurve, "interpolate", true_interpolate)
    large = _parse_curve(
        "".join(f"{age} 100 10\n" for age in range(9501)).encode(), "synthetic"
    )
    assert checked_interpolate(large, Fraction(10001, 2), checker).index == 5000

    def request(payload: dict[str, object]) -> tuple[int, bytes]:
        result = subprocess.run(
            [str(checker)],
            input=json.dumps([payload]).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        return result.returncode, result.stdout

    base: dict[str, object] = {
        "axis": [0, 5, 15],
        "index": 0,
        "lower": 0,
        "upper": 5,
        "point": 5,
    }
    assert request(base) == (1, b"rejected\n")
    assert request({**base, "upper": 15, "point": 2}) == (1, b"rejected\n")
    assert request({**base, "index": 1, "lower": 5, "upper": 15}) == (0, b"accepted\n")
    assert request({**base, "index": 1, "lower": 5, "upper": 15, "point": 15}) == (
        0,
        b"accepted\n",
    )
    assert request({**base, "axis": [0, 6, 15]}) == (1, b"rejected\n")
    assert request({**base, "axis": [0, 5, 5]}) == (1, b"rejected\n")
