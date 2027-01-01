"""Exact arithmetic on bounded HYDE area tokens, independent of Decimal context."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re

_MAX_TOKEN_LENGTH = 512
_MAX_DIGITS = 256
_MAX_EXPONENT = 1024
_AREA_TOKEN = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z")


def parse_area(token: str) -> Decimal:
    """Admit finite nonnegative source areas at a bounded decimal scale."""
    if len(token) > _MAX_TOKEN_LENGTH:
        raise ValueError("HYDE area token exceeds the supported length")
    if _AREA_TOKEN.fullmatch(token) is None:
        raise ValueError("HYDE area token is not a supported decimal numeral")
    try:
        value = Decimal(token)
    except InvalidOperation as error:
        raise ValueError("HYDE area is not numeric") from error
    if not value.is_finite() or value < 0:
        raise ValueError("Missing or negative HYDE cropland area")
    _parts(value)
    return value


def _parts(value: Decimal, *, bound_coefficient: bool = True) -> tuple[int, int]:
    sign, digits, exponent = value.as_tuple()
    if (
        not isinstance(exponent, int)
        or abs(exponent) > _MAX_EXPONENT
        or (bound_coefficient and len(digits) > _MAX_DIGITS)
    ):
        raise ValueError("HYDE area exceeds the supported decimal scale or coefficient")
    coefficient = int("".join(str(digit) for digit in digits))
    return (-coefficient if sign else coefficient), exponent


class ExactAreaSum:
    """Accumulate integer coefficients at the finest scale encountered."""

    def __init__(self) -> None:
        """Start with zero area at unit scale."""
        self.coefficient = 0
        self.exponent = 0

    def add(self, value: Decimal) -> None:
        """Add an admitted area without rounding its coefficient."""
        coefficient, exponent = _parts(value)
        shared_exponent = min(self.exponent, exponent)
        self.coefficient = self.coefficient * 10 ** (
            self.exponent - shared_exponent
        ) + coefficient * 10 ** (exponent - shared_exponent)
        self.exponent = shared_exponent

    def value(self) -> Decimal:
        """Return the exact total at the accumulated scale."""
        sign, digits, _ = Decimal(self.coefficient).as_tuple()
        return Decimal((sign, digits, self.exponent))


def area_difference(left: Decimal, right: Decimal) -> Decimal:
    """Subtract admitted decimals exactly, preserving their shared scale."""
    left_coefficient, left_exponent = _parts(left, bound_coefficient=False)
    right_coefficient, right_exponent = _parts(right, bound_coefficient=False)
    exponent = min(left_exponent, right_exponent)
    coefficient = left_coefficient * 10 ** (
        left_exponent - exponent
    ) - right_coefficient * 10 ** (right_exponent - exponent)
    sign, digits, _ = Decimal(coefficient).as_tuple()
    return Decimal((sign, digits, exponent))
