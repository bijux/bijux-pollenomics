"""Preserve count integrality before narrowing numeric source values."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import numpy as np

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import _reject_masked_values, integer


def _require_exact_count_tokens(value: object) -> None:
    """Check text and exact numeric objects before binary64 can erase fractions."""
    _reject_masked_values(value, "counts")
    try:
        raw = np.asarray(value)
        if raw.dtype.kind in "iuf" and raw.dtype.itemsize <= 8:
            return
        if raw.dtype.kind == "f":
            if (
                not np.isfinite(raw).all()
                or np.any(raw < 0)
                or np.any(raw != np.floor(raw))
                or np.any(raw >= 2**53)
            ):
                raise ValidationError(
                    "Exact nonnegative integer counts below 2**53 required"
                )
            return
        original = (
            raw if isinstance(value, np.ndarray) else np.asarray(value, dtype=object)
        )
    except (TypeError, ValueError, OverflowError) as error:
        if isinstance(error, ValidationError):
            raise
        raise ValidationError("Counts must be a numerical matrix") from error
    for item in original.flat:
        if not isinstance(item, (str, bytes, Decimal, Fraction, np.floating)):
            continue
        try:
            integer(item, "counts", minimum=0)
        except ValidationError as error:
            # Decimal's exponent range is bounded even for a true zero. Keep
            # zero spellings accepted by Python's floating grammar without
            # parsing or bounding the exponent as an integer.
            if isinstance(item, (str, bytes)):
                try:
                    text = item.decode("ascii") if isinstance(item, bytes) else item
                    mantissa = text.strip().split("e", 1)[0].split("E", 1)[0]
                    digits = [
                        character for character in mantissa if character.isdecimal()
                    ]
                    if (
                        float(item) == 0.0
                        and digits
                        and all(int(digit) == 0 for digit in digits)
                    ):
                        continue
                except (TypeError, ValueError, OverflowError):
                    pass
            raise ValidationError(
                "Exact nonnegative integer counts below 2**53 required"
            ) from error
