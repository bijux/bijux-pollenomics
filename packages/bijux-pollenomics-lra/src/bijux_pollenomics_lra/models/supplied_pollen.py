"""Admission for explicitly declared supplied pollen draw representations."""

from fractions import Fraction
from typing import Any

import numpy as np

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import _reject_masked_values

FIXED_TOTAL_POLLEN_COUNTS = "fixed-total-counts-v1"
POLLEN_PERCENTAGE_COMPOSITION = "percentage-composition-v1"
_MAX_EXACT_COUNT = 2**53 - 1
_PERCENTAGE_CLOSURE_TOLERANCE = Fraction(1, 10**10)


def supplied_pollen_provenance(contract: str | None) -> dict[str, str]:
    """Describe the admitted representation without inferring a sampling law."""
    if contract is None:
        return {}
    return {
        "supplied_pollen_contract": contract,
        "supplied_pollen_origin": "caller_supplied",
        "supplied_pollen_sampling_law": "unverified",
    }


def validate_percentage_pollen(draws: object, expected_shape: tuple[int, ...]) -> None:
    """Admit percentage-point vectors without modifying or rescaling them.

    Closure is checked against 100 with an absolute tolerance of 1e-10
    percentage points on exact represented binary64 values. Masked values are
    unresolved and refused before conversion.
    """
    _reject_masked_values(draws, "Percentage pollen draws")
    values = np.asarray(draws, dtype=object)
    if values.shape != expected_shape or not expected_shape or expected_shape[-1] == 0:
        raise ValidationError("Percentage pollen draw axes differ from expected axes")
    for row in values.reshape(-1, expected_shape[-1]):
        total = Fraction()
        for value in row:
            if isinstance(value, np.generic):
                if (
                    type(value) is not value.dtype.type
                    or value.dtype.kind not in "iuf"
                    or value.dtype.itemsize > 8
                ):
                    raise ValidationError(
                        "Percentage pollen requires supported numeric scalars"
                    )
            elif type(value) not in (int, float):
                raise ValidationError(
                    "Percentage pollen requires supported numeric scalars"
                )
            if value < 0 or value > 100 or not np.isfinite(value):
                raise ValidationError(
                    "Percentage pollen values must be finite and within 0–100"
                )
            total += Fraction.from_float(float(value))
        if abs(total - 100) > _PERCENTAGE_CLOSURE_TOLERANCE:
            raise ValidationError(
                "Percentage pollen draws must sum to 100 percentage points"
            )


def _count(value: Any) -> int:
    """Admit exactly represented, nonnegative integer counts, excluding booleans."""
    if isinstance(value, np.generic):
        if (
            type(value) is not value.dtype.type
            or value.dtype.kind not in "iuf"
            or value.dtype.itemsize > 8
        ):
            raise ValidationError(
                "Fixed-total pollen counts require supported numeric scalars"
            )
    elif type(value) not in (int, float):
        raise ValidationError(
            "Fixed-total pollen counts require supported numeric scalars"
        )
    if value < 0 or value > _MAX_EXACT_COUNT or not np.isfinite(value):
        raise ValidationError("Fixed-total pollen counts exceed supported finite range")
    integer = int(value)
    if value != integer:
        raise ValidationError("Fixed-total pollen counts must be integral")
    return integer


def validate_fixed_total_pollen(
    observed: object, draws: object, expected_shape: tuple[int, ...]
) -> None:
    """Check each positional draw against its observed sample's total and support.

    The leading draw axis indexes observed samples. Other leading axes index
    repeats or rings. Exact integer sums avoid binary64 summation loss. Masked
    values are unresolved and refused before conversion.
    """
    _reject_masked_values(observed, "Observed pollen counts")
    _reject_masked_values(draws, "Fixed-total pollen draws")
    source = np.asarray(observed, dtype=object)
    values = np.asarray(draws, dtype=object)
    if (
        source.ndim != 2
        or values.ndim < 2
        or values.shape != expected_shape
        or values.shape[0] != source.shape[0]
        or values.shape[-1] != source.shape[1]
    ):
        raise ValidationError(
            "Fixed-total pollen draw axes differ from observed samples"
        )
    for sample, sample_draws in zip(source, values, strict=True):
        counts = [_count(value) for value in sample]
        total = sum(counts)
        if total <= 0 or total > _MAX_EXACT_COUNT:
            raise ValidationError("Fixed-total observed pollen total is unsupported")
        for row in sample_draws.reshape(-1, len(counts)):
            sampled = [_count(value) for value in row]
            if sum(sampled) != total:
                raise ValidationError(
                    "Fixed-total pollen draw total differs from observed total"
                )
            if any(
                draw > 0 and count == 0
                for count, draw in zip(counts, sampled, strict=True)
            ):
                raise ValidationError(
                    "Fixed-total pollen draw creates unsupported taxon counts"
                )
