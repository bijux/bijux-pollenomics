"""Decimal-to-binary64 admission for saved LRA numerical identities."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import math


def finite_binary64(token: str) -> float:
    """Refuse nonfinite and nonzero-to-zero conversion; retain normal rounding.

    This does not promise exact representation of every decimal value. It avoids
    conflating a nonzero source number with the binary64 pairing key zero.
    """
    try:
        exact = Decimal(token)
        value = float(exact)
    except (InvalidOperation, ValueError, OverflowError) as exc:
        raise ValueError("Invalid numerical value") from exc
    if not exact.is_finite() or not math.isfinite(value):
        raise ValueError("Nonfinite numerical value")
    if exact != 0 and value == 0:
        raise ValueError("Nonzero numerical value underflows binary64")
    return value
