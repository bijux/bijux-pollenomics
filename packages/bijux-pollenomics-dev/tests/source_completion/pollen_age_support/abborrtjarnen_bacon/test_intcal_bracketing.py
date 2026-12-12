"""Independent exact controls for the source-bound bracketing observer."""

from fractions import Fraction as F
import hashlib
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.intcal_bracketing import (
    _parse_curve,
    load_pinned_intcal20,
)


def test_exact_adjacent_interval_and_interpolated_columns() -> None:
    curve = _parse_curve(b"0 100 10\n5 120 20\n15 110 30\n", "synthetic")
    start = curve.interpolate(0)
    midpoint = curve.interpolate(F(5, 2))
    knot = curve.interpolate(5)
    final = curve.interpolate(15)
    assert (start.index, start.weight, start.mean, start.uncertainty) == (
        0,
        F(0),
        F(100),
        F(10),
    )
    assert (midpoint.index, midpoint.weight, midpoint.mean, midpoint.uncertainty) == (
        0,
        F(1, 2),
        F(110),
        F(15),
    )
    assert (knot.index, knot.weight, knot.mean, knot.uncertainty) == (
        1,
        F(0),
        F(120),
        F(20),
    )
    assert (final.index, final.weight, final.mean, final.uncertainty) == (
        1,
        F(1),
        F(110),
        F(30),
    )
    assert midpoint.student_t_residual_ratio(F(100), F(5)) == F(2, 5)
    with pytest.raises(ValueError, match="positive"):
        midpoint.student_t_residual_ratio(F(100), F(0))
    invalid_values: tuple[Any, ...] = (-1, 16, True, 2.5)
    for invalid in invalid_values:
        with pytest.raises(ValueError):
            curve.interpolate(invalid)


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"0 1 2\n0 2 3\n",
        b"1 1 2\n0 2 3\n",
        b"0 1 -2\n1 2 3\n",
        b"0 1 nan\n1 2 3\n",
        b"0 1 2\n1 2\n",
    ],
)
def test_invalid_curve_data_refuse(body: bytes) -> None:
    with pytest.raises(ValueError):
        _parse_curve(body, "synthetic")


def test_changed_curve_is_not_authenticated(tmp_path: Path) -> None:
    path = tmp_path / "curve.14c"
    path.write_bytes(b"0 199 11\n1 197 11\n")
    with pytest.raises(ValueError, match="pinned"):
        load_pinned_intcal20(path)


def test_pinned_source_observer_when_supplied() -> None:
    import os

    raw = os.environ.get("BIJUX_INTCAL20_CURVE")
    if raw is None:
        pytest.skip("Pinned public IntCal20 source not supplied to this test")
    path = Path(raw)
    curve = load_pinned_intcal20(path)
    assert curve.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert len(curve.rows) == 9501
    relevant = [row for row in curve.rows if 5000 <= row.age <= 15000]
    assert len(relevant) == 2001
    for row in relevant:
        actual = curve.interpolate(row.age)
        assert (actual.mean, actual.uncertainty) == (row.mean, row.uncertainty)
    for left, right in zip(relevant, relevant[1:], strict=False):
        actual = curve.interpolate((left.age + right.age) / 2)
        assert (actual.lower, actual.upper) == (left, right)
        assert actual.mean == (left.mean + right.mean) / 2
        assert actual.uncertainty == (left.uncertainty + right.uncertainty) / 2
    assert curve.interpolate(F(17635, 2)).student_t_residual_ratio(F(8000), F(35)) == F(
        9, 1666
    )
    assert curve.interpolate(F(17645, 2)).student_t_residual_ratio(F(8000), F(35)) == F(
        25, 1666
    )
