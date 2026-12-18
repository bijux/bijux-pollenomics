"""Validate source-owned ring radius relationships before float conversion."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from fractions import Fraction

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import _snapshot_scalar_arrays


def _validate_circular_areas(
    inner: np.ndarray, outer: np.ndarray, area: np.ndarray, land: np.ndarray
) -> None:
    """Validate square-metre annuli and terrestrial support for a scientific run.

    A relative tolerance of 1e-8 permits ordinary binary64 arithmetic in the
    computed annulus area. It does not admit uncertainty in source geometry.
    Terrestrial area is bounded exactly by the supplied area so the fraction
    passed to the model never exceeds one.
    """
    with np.errstate(over="ignore", under="ignore", invalid="ignore", divide="ignore"):
        expected = ((outer - inner) * outer) * (np.pi * (1 + inner / outer))
        relative_error = np.abs(area / expected - 1)
    if (
        not np.isfinite(expected).all()
        or np.any(expected <= 0)
        or not np.isfinite(relative_error).all()
        or np.any(relative_error > 1e-8)
    ):
        raise ValidationError("ring must be circular annulus area in square metres")
    if np.any(land > area):
        raise ValidationError("terrestrial area must lie between zero and ring area")


def _exact_radius(value: object) -> Fraction:
    """Read supported radius scalars exactly, with bounded rational size."""
    if isinstance(value, (bool, np.bool_)):
        raise ValidationError("Ring radii must contain numbers, excluding booleans")
    if type(value) is Fraction:
        result = value
    elif type(value) is int:
        result = Fraction(value)
    elif type(value) is float or (
        isinstance(value, np.floating) and type(value) is value.dtype.type
    ):
        if not np.isfinite(value):
            raise ValidationError("Ring radii must be finite")
        numerator, denominator = value.as_integer_ratio()
        result = Fraction(numerator, denominator)
    elif isinstance(value, np.integer) and type(value) is value.dtype.type:
        result = Fraction(int(value))
    elif type(value) in (Decimal, str, bytes, np.str_, np.bytes_):
        if isinstance(value, (str, bytes)) and len(value) > 4096:
            raise ValidationError("Ring radius exact precision exceeds its limit")
        try:
            if isinstance(value, bytes):
                value = value.decode("ascii")
        except UnicodeDecodeError as error:
            raise ValidationError("Ring radii must be finite") from error
        try:
            if isinstance(value, Decimal):
                number = value
            else:
                assert isinstance(value, str)
                number = Decimal(value)
        except (InvalidOperation, ValueError, TypeError) as error:
            raise ValidationError("Ring radii must be finite") from error
        exponent = number.as_tuple().exponent
        if not number.is_finite() or not isinstance(exponent, int):
            raise ValidationError("Ring radii must be finite")
        if abs(exponent) > 1024 or len(number.as_tuple().digits) > 1024:
            raise ValidationError("Ring radius exact precision exceeds its limit")
        result = Fraction(number)
    else:
        raise ValidationError("Ring radii require supported exact numeric types")
    if result.numerator.bit_length() > 4096 or result.denominator.bit_length() > 4096:
        raise ValidationError("Ring radius exact precision exceeds its limit")
    return result


def _capture_source_radii(radii: pd.DataFrame) -> pd.DataFrame:
    """Copy and freeze scalar radius columns before any numeric conversion."""
    result = radii.copy(deep=True)
    for column in ("inner", "outer", "mean"):
        values = _snapshot_scalar_arrays(result[column].tolist(), "ring radius")
        if result[column].dtype.kind == "O":
            result[column] = pd.Series(values, index=result.index, dtype=object)
    return result


def _validate_representable_radii(radii: pd.DataFrame) -> None:
    """Refuse boundaries whose exact values change in the kernel's binary64 input."""
    for column in ("inner", "outer"):
        for value in radii[column]:
            exact = _exact_radius(value)
            try:
                converted = float(exact)
            except OverflowError as error:
                raise ValidationError(
                    "Ring boundary is not representable as binary64"
                ) from error
            if not np.isfinite(converted) or Fraction.from_float(converted) != exact:
                raise ValidationError("Ring boundary is not representable as binary64")


def _validate_source_areas(radii: pd.DataFrame) -> None:
    """Compare source areas before binary64 conversion can erase their order."""
    for supplied_ring, supplied_land in zip(
        radii["ring"], radii["terrestrial"], strict=True
    ):
        try:
            ring = _exact_radius(supplied_ring)
            land = _exact_radius(supplied_land)
        except ValidationError as error:
            raise ValidationError(
                "ring and terrestrial areas require finite numbers"
            ) from error
        if ring <= 0 or land < 0 or land > ring:
            raise ValidationError(
                "terrestrial area must lie between zero and ring area"
            )
        try:
            converted_land = float(land)
        except OverflowError as error:
            raise ValidationError(
                "terrestrial area must be representable as float"
            ) from error
        if land > 0 and converted_land == 0:
            raise ValidationError("terrestrial area cannot lose positive support")


def _validate_source_radii(
    radii: pd.DataFrame, *, contiguous_shore: float | None = None
) -> None:
    """Compare recognized source values without first rounding them to float."""
    inner = [_exact_radius(value) for value in radii["inner"]]
    outer = [_exact_radius(value) for value in radii["outer"]]
    means = [_exact_radius(value) for value in radii["mean"]]
    if contiguous_shore is not None and inner:
        shore = _exact_radius(contiguous_shore)
        if inner[0] != shore:
            raise ValidationError("Rings must start at the declared basin shore")
    for i, (low, high, mean) in enumerate(zip(inner, outer, means, strict=True)):
        if low < 0 or high <= low:
            raise ValidationError("Every ring needs inner >= 0 and outer > inner")
        previous = outer[i - 1] if i else None
        if previous is not None and low < previous:
            raise ValidationError(
                "Rings must not overlap", reason_code="overlapping_rings"
            )
        if contiguous_shore is not None and previous is not None and low != previous:
            raise ValidationError("Rings must be contiguous")
        if mean < low or mean > high:
            raise ValidationError(
                "Ring mean must lie within its interval",
                reason_code="invalid_ring_mean",
            )
