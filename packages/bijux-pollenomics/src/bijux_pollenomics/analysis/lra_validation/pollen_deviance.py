"""Directed bounds for the count-conditioned pollen likelihood ratio."""

from __future__ import annotations

from decimal import (
    ROUND_CEILING,
    ROUND_FLOOR,
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    localcontext,
)

from .contracts import ValidationRefusal

_PRECISIONS = (32, 64, 128, 256)


def _log_bounds(value: Decimal, precision: int) -> tuple[Decimal, Decimal]:
    if value == 1:
        return Decimal(0), Decimal(0)
    with localcontext(_decimal_context(precision, ROUND_HALF_EVEN)):
        rounded = value.ln()
        # Decimal.ln is correctly rounded to nearest, so adjacent representable
        # decimals strictly enclose the exact logarithm, including at zero.
        return rounded.next_minus(), rounded.next_plus()


def _deviance_bounds(
    values: list[tuple[int, float]], total: int, precision: int
) -> tuple[Decimal, Decimal]:
    total_lower, total_upper = _log_bounds(Decimal(total), precision)
    lower = upper = Decimal(0)
    count_logs: dict[int, tuple[Decimal, Decimal]] = {}
    down = _decimal_context(precision, ROUND_FLOOR)
    up = _decimal_context(precision, ROUND_CEILING)
    for count, prediction in values:
        if count not in count_logs:
            count_logs[count] = _log_bounds(Decimal(count), precision)
        count_lower, count_upper = count_logs[count]
        prediction_lower, prediction_upper = _log_bounds(
            Decimal.from_float(prediction), precision
        )
        with localcontext(down):
            lower += Decimal(count) * (count_lower - total_upper - prediction_upper)
        with localcontext(up):
            upper += Decimal(count) * (count_upper - total_lower - prediction_lower)
    with localcontext(down):
        lower *= 2
    with localcontext(up):
        upper *= 2
    return lower, upper


def _decimal_context(precision: int, rounding: str) -> Context:
    """Keep interval arithmetic independent of mutable process defaults."""
    return Context(
        prec=precision,
        rounding=rounding,
        Emin=-999999,
        Emax=999999,
        capitals=1,
        clamp=0,
        flags=[],
        traps=[InvalidOperation, DivisionByZero, Overflow],
    )


def certified_pollen_deviance(values: list[tuple[int, float]], total: int) -> float:
    """Round the likelihood ratio of represented fractions, or refuse its precision."""
    if all(
        numerator * total == count * denominator
        for count, probability in values
        for numerator, denominator in (probability.as_integer_ratio(),)
    ):
        return 0.0
    for precision in _PRECISIONS:
        lower, upper = _deviance_bounds(values, total, precision)
        # Rounding is monotone: matching rounded endpoints certify every value
        # in the clamped interval, including the intentional historical zero floor.
        rounded_lower = float(max(Decimal(0), lower))
        rounded_upper = float(max(Decimal(0), upper))
        if rounded_lower == rounded_upper:
            return rounded_lower
    raise ValidationRefusal(
        "pollen_deviance_uncertified",
        "Certified pollen deviance exhausted its precision budget",
    )
