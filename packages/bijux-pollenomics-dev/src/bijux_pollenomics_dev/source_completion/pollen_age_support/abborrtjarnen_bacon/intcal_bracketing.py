"""Exact bracketing observer for the pinned IntCal20 mean and uncertainty.

This observer is separate from the rbacon sampler and does not change or
replay any previously fitted chronology. Fractions describe table tokens and
query ages exactly; they do not prove source authenticity or measurement truth.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from fractions import Fraction
import hashlib
from pathlib import Path

from .inputs import CURVE_SHA256


@dataclass(frozen=True)
class CurveRow:
    """One exact calibration-table age, mean and uncertainty row."""

    age: Fraction
    mean: Fraction
    uncertainty: Fraction


@dataclass(frozen=True)
class BracketedValue:
    """The two source rows, exact interpolation weight and resulting columns."""

    index: int
    lower: CurveRow
    upper: CurveRow
    age: Fraction
    weight: Fraction
    mean: Fraction
    uncertainty: Fraction

    def student_t_residual_ratio(
        self, measured_age: int | Fraction, error: int | Fraction
    ) -> Fraction:
        """Exact squared residual over measurement plus curve variance.

        For positive t parameters, the native energy is increasing in this
        ratio. This does not certify the floating logarithm or model posterior.
        """
        if (
            isinstance(measured_age, bool)
            or not isinstance(measured_age, (int, Fraction))
            or isinstance(error, bool)
            or not isinstance(error, (int, Fraction))
        ):
            raise ValueError("measurement and error must be exact rationals")
        if error <= 0:
            raise ValueError("measurement error must be positive")
        return (measured_age - self.mean) ** 2 / (error**2 + self.uncertainty**2)


@dataclass(frozen=True)
class _IntCalCurve:
    """Immutable captured table, carrying the exact source-byte identity."""

    sha256: str
    rows: tuple[CurveRow, ...]

    def interpolate(self, age: Fraction | int) -> BracketedValue:
        """Select adjacent knots, with the last endpoint in the last interval."""
        if isinstance(age, bool) or not isinstance(age, (int, Fraction)):
            raise ValueError("age must be an exact rational or integer")
        point = Fraction(age)
        axis = [row.age for row in self.rows]
        if point < axis[0] or point > axis[-1]:
            raise ValueError("age is outside the captured curve")
        index = min(bisect_right(axis, point) - 1, len(axis) - 2)
        left, right = self.rows[index : index + 2]
        weight = (point - left.age) / (right.age - left.age)
        return BracketedValue(
            index,
            left,
            right,
            point,
            weight,
            left.mean + weight * (right.mean - left.mean),
            left.uncertainty + weight * (right.uncertainty - left.uncertainty),
        )


def _parse_curve(body: bytes, digest: str) -> _IntCalCurve:
    try:
        tokens = [line.split() for line in body.decode("ascii").splitlines()]
        if len(tokens) < 2 or any(len(row) != 3 for row in tokens):
            raise ValueError("curve must contain three numeric columns")
        rows = tuple(CurveRow(*(Fraction(value) for value in row)) for row in tokens)
    except (UnicodeError, ValueError, ZeroDivisionError) as error:
        raise ValueError("invalid calibration table") from error
    if any(row.uncertainty < 0 for row in rows) or any(
        left.age >= right.age for left, right in zip(rows, rows[1:], strict=False)
    ):
        raise ValueError("curve ages must increase and uncertainty must be nonnegative")
    return _IntCalCurve(digest, rows)


def load_pinned_intcal20(path: Path) -> _IntCalCurve:
    """Capture and authenticate the exact three-column profile table once."""
    body = path.read_bytes()
    digest = hashlib.sha256(body).hexdigest()
    if digest != CURVE_SHA256:
        raise ValueError("IntCal20 curve bytes differ from the pinned source")
    curve = _parse_curve(body, digest)
    if len(curve.rows) != 9501:
        raise ValueError("IntCal20 curve row count differs from the native profile")
    return curve
