"""Exercise adjacent selection and interpolation together with proof checkers."""

from dataclasses import replace
from fractions import Fraction
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.checked_calibration import (
    checked_interpolate,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.intcal_bracketing import (
    BracketedValue,
    _IntCalCurve,
    _parse_curve,
)


def test_both_checkers_bind_the_observer(monkeypatch: pytest.MonkeyPatch) -> None:
    adjacent = os.environ.get("BIJUX_LRA_ADJACENT_BRACKET_CHECKER")
    linear = os.environ.get("BIJUX_LRA_INTCAL_LINEAR_BRACKET_CHECKER")
    if not adjacent or not linear:
        pytest.skip("Both compiled calibration checkers are required")
    first, second = Path(adjacent), Path(linear)
    curve = _parse_curve(b"0 100 10\n5 120 20\n15 110 30\n", "synthetic")
    for point in (Fraction(0), Fraction(5, 2), Fraction(5), Fraction(15)):
        assert checked_interpolate(curve, point, first, second) == curve.interpolate(
            point
        )
    original = _IntCalCurve.interpolate
    for field in ("mean", "uncertainty", "weight"):

        def changed(
            self: _IntCalCurve, age: Fraction | int, field: str = field
        ) -> BracketedValue:
            value = original(self, age)
            return replace(value, **{field: getattr(value, field) + 1})

        monkeypatch.setattr(_IntCalCurve, "interpolate", changed)
        with pytest.raises(ValueError, match="interpolation"):
            checked_interpolate(curve, Fraction(2), first, second)

    def inexact(self: _IntCalCurve, age: Fraction | int) -> BracketedValue:
        return replace(original(self, age), mean=1.0)  # type: ignore[arg-type]

    monkeypatch.setattr(_IntCalCurve, "interpolate", inexact)
    with pytest.raises(ValueError, match="values must be exact"):
        checked_interpolate(curve, Fraction(2), first, second)
    monkeypatch.setattr(_IntCalCurve, "interpolate", original)
    with pytest.raises(ValueError, match="could not run"):
        checked_interpolate(curve, Fraction(2), first, Path("/missing/linear-checker"))
