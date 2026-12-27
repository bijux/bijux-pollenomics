"""Normalize JSON configuration scalars without importing an LRA engine."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import math
from typing import cast

from ..inputs.numeric_identity import finite_binary64


def _scalar(value: object) -> int | float | str:
    """Unwrap a singleton JSON array, preserving the engine's scalar contract."""
    seen: set[int] = set()
    while isinstance(value, list):
        if id(value) in seen or len(value) != 1:
            raise ValueError("Configuration value must be scalar")
        seen.add(id(value))
        value = value[0]
    if type(value) not in (int, float, str):
        raise ValueError("Configuration value must be numeric, excluding booleans")
    return cast(int | float | str, value)


def reveals_cutoff(value: object) -> float:
    """Return the finite positive binary64 cutoff consumed by REVEALS."""
    number = finite_binary64(str(_scalar(value)))
    if number <= 0:
        raise ValueError("REVEALS cutoff must be positive")
    return number


def reveals_iterations(value: object) -> int:
    """Return an exact positive iteration count without binary64 rounding."""
    value = _scalar(value)
    try:
        if type(value) is float:
            if not math.isfinite(value):
                raise ValueError("Nonfinite iteration count")
            numerator, denominator = value.as_integer_ratio()
            if denominator != 1:
                raise ValueError("Fractional iteration count")
            result = numerator
        elif type(value) is int:
            result = value
        else:
            number = Decimal(value)
            if (
                not number.is_finite()
                or (not number.is_zero() and number.adjusted() > 308)
                or number != number.to_integral_value()
            ):
                raise ValueError("Invalid iteration count")
            result = int(number)
    except (InvalidOperation, OverflowError) as exc:
        raise ValueError("Invalid iteration count") from exc
    if result < 1 or result.bit_length() > 1024:
        raise ValueError("REVEALS iterations must be positive")
    return result
