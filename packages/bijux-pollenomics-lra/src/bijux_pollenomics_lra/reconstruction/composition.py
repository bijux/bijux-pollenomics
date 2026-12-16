"""Declared nonnegative compositions derived from raw analytical LOVE draws."""

from __future__ import annotations

from fractions import Fraction

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.covariance import (
    exact_binary64_sample_covariance,
    integer_binary64_sample_covariance,
)

MAX_COVARIANCE_ENTRIES = 100_000
COVARIANCE_EXACT_WORK_BUDGET = 500_000
COVARIANCE_EXACT_ZERO_WORK_BUDGET = 100_000
COVARIANCE_INTEGER_WORK_BUDGET = 6_000_000
COVARIANCE_INTEGER_MAX_OPERAND_BITS = 256
COVARIANCE_INTEGER_MAX_CELLS = 100_000


class LoveCoverDrawError(ValidationError):
    """A cover population cannot be summarized safely; retain draw statuses."""

    def __init__(self, status: np.ndarray, empty_rings: tuple[int, ...]) -> None:
        """Preserve the complete draw status and unavailable ring indices."""
        self.draw_status = status.copy()
        self.empty_ring_indices = empty_rings
        if (status == "support_unresolved").any():
            message = "LOVE positive support was lost during numerical closure"
            reason = "positive_love_cover_unresolved"
        elif empty_rings:
            message = (
                f"LOVE rings {empty_rings} have no valid cover draws after clipping"
            )
            reason = "no_valid_love_cover_draws"
        else:
            message = "LOVE cover contains nonfinite draw vectors"
            reason = "nonfinite_love_cover"
        super().__init__(message, reason_code=reason)


def _exact_covariance_column(
    selected: np.ndarray, index: int, cache: dict[int, tuple[Fraction, ...]]
) -> tuple[Fraction, ...]:
    """Cache exact rational representations of the retained binary64 draws."""
    if index not in cache:
        cache[index] = tuple(
            Fraction.from_float(float(value)) for value in selected[:, index]
        )
    return cache[index]


_DRAW_STATUSES = frozenset(
    {"valid", "unsupported", "nonfinite", "zero_positive_mass", "support_unresolved"}
)


def _ring_mask(samples: np.ndarray, valid_rings: np.ndarray) -> np.ndarray:
    """Require one explicit Boolean support decision for every ring."""
    mask = np.asarray(valid_rings)
    if (
        samples.ndim != 3
        or mask.dtype != np.dtype(bool)
        or mask.shape != (samples.shape[1],)
    ):
        raise ValidationError(
            "LOVE cover requires a Boolean mask matching the ring axis"
        )
    return mask


def conditioned_draw_covariance(
    cover: np.ndarray, status: np.ndarray, taxa: list[str]
) -> pd.DataFrame:
    """Return sample covariance over valid draws and supplied component axes.

    Supplied axes may be a subset, so full compositional closure is not asserted.
    Every selected component must be a finite fraction in [0, 1]. No
    total-mass or closure test is performed for the selected axes.
    """
    if (
        cover.ndim != 3
        or status.shape != cover.shape[:2]
        or len(taxa) != cover.shape[2]
        or len(set(taxa)) != len(taxa)
    ):
        raise ValidationError("LOVE covariance draw or taxon axes differ")
    if not np.isin(status, tuple(_DRAW_STATUSES)).all():
        raise ValidationError("Unknown LOVE covariance draw status")
    unsupported = status == "unsupported"
    if np.any(unsupported.any(axis=0) & ~unsupported.all(axis=0)):
        raise ValidationError("LOVE ring support must be consistent across draws")
    if cover.shape[1] * len(taxa) ** 2 > MAX_COVARIANCE_ENTRIES:
        raise ValidationError(
            "LOVE covariance exceeds the 100000-entry output limit",
            reason_code="love_covariance_resource_limit",
        )
    rows: list[dict[str, object]] = []
    exact_work_remaining = COVARIANCE_EXACT_WORK_BUDGET
    zero_work_remaining = COVARIANCE_EXACT_ZERO_WORK_BUDGET
    integer_work_remaining = COVARIANCE_INTEGER_WORK_BUDGET
    for ring in range(cover.shape[1]):
        valid = status[:, ring] == "valid"
        selected = cover[valid, ring, :]
        count = int(valid.sum())
        if not np.isfinite(selected).all():
            raise ValidationError("Valid LOVE covariance draws must be finite")
        if ((selected < 0) | (selected > 1)).any():
            raise ValidationError(
                "Valid LOVE covariance components must be fractions in [0, 1]"
            )
        width = len(taxa)
        exact_work = count * (width + width * (width + 1) // 2)
        all_constant = count > 1 and not np.any(selected != selected[0])
        exact_used = count > 1 and exact_work <= exact_work_remaining
        integer_matrix = None
        if (
            count >= 100
            and not all_constant
            and not exact_used
            and exact_work <= integer_work_remaining
            and count * width <= COVARIANCE_INTEGER_MAX_CELLS
        ):
            integer_work_remaining -= exact_work
            integer_matrix = integer_binary64_sample_covariance(
                selected, max_operand_bits=COVARIANCE_INTEGER_MAX_OPERAND_BITS
            )
        if all_constant:
            matrix = np.zeros((width, width))
        elif exact_used:
            matrix = exact_binary64_sample_covariance(selected)
            exact_work_remaining -= exact_work
        elif integer_matrix is not None:
            matrix = integer_matrix
        elif count > 1:
            with np.errstate(over="ignore", under="ignore", invalid="ignore"):
                matrix = np.atleast_2d(np.cov(selected, rowvar=False, ddof=1))
        else:
            matrix = np.full((len(taxa), len(taxa)), np.nan)
        if count > 1 and not exact_used and integer_matrix is None and not all_constant:
            varying = np.any(selected != selected[0], axis=0)
            # Identical stored values have exactly zero covariance even if the
            # floating-point mean introduces a spurious rounding residual.
            matrix[~varying, :] = 0
            matrix[:, ~varying] = 0
            exact: dict[int, tuple[Fraction, ...]] = {}
            for i in range(len(taxa)):
                for j in range(i, len(taxa)):
                    if not varying[i] or not varying[j]:
                        continue
                    if matrix[i, j] != 0:
                        matrix[i, j] = matrix[j, i] = np.nan
                        continue
                    new_columns = len({i, j} - set(exact))
                    work = count * (1 + new_columns)
                    if work > zero_work_remaining:
                        matrix[i, j] = matrix[j, i] = np.nan
                        continue
                    zero_work_remaining -= work
                    left = _exact_covariance_column(selected, i, exact)
                    right = _exact_covariance_column(selected, j, exact)
                    numerator = count * sum(
                        a * b for a, b in zip(left, right, strict=True)
                    ) - sum(left) * sum(right)
                    if numerator:
                        matrix[i, j] = matrix[j, i] = np.nan
        missing_status = (
            "unsupported"
            if count == 0 and np.all(status[:, ring] == "unsupported")
            else "insufficient_draws"
        )
        rows.extend(
            {
                "ring": f"ring_{ring + 1}",
                "taxon_i": name_i,
                "taxon_j": name_j,
                "valid_draws": count,
                "covariance": matrix[i, j],
                "covariance_status": (
                    missing_status
                    if count < 2
                    else "numerically_unresolved"
                    if not np.isfinite(matrix[i, j])
                    else "estimated"
                ),
            }
            for i, name_i in enumerate(taxa)
            for j, name_j in enumerate(taxa)
        )
    return pd.DataFrame(
        rows,
        columns=[
            "ring",
            "taxon_i",
            "taxon_j",
            "valid_draws",
            "covariance",
            "covariance_status",
        ],
    )


def condition_love_cover(
    samples: np.ndarray, valid_rings: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Close complete draw vectors per ring and retain a status for each attempt.

    Summaries of each supported ring must use the same valid draws for every
    taxon. Different rings may have different conditioning populations.
    Refuse the population if numerical closure loses a surviving positive
    component, retaining every draw status in the exception.
    """
    valid_rings = _ring_mask(samples, valid_rings)
    cover = np.full_like(samples, np.nan, dtype=float)
    status = np.full(samples.shape[:2], "unsupported", dtype="<U18")
    empty_rings = []
    for ring in np.flatnonzero(valid_rings):
        values = samples[:, ring, :]
        finite = np.isfinite(values).all(axis=1)
        positive = np.maximum(np.where(finite[:, None], values, 0), 0)
        scales = positive.max(axis=1)
        valid = finite & (scales > 0)
        status[:, ring] = np.where(~finite, "nonfinite", "zero_positive_mass")
        status[valid, ring] = "valid"
        if not valid.any():
            empty_rings.append(int(ring))
            continue
        with np.errstate(under="ignore"):
            scaled = positive[valid] / scales[valid, None]
            closed = np.asarray(
                scaled / scaled.sum(axis=1, keepdims=True), dtype=cover.dtype
            )
        lost = np.any((positive[valid] > 0) & (closed == 0), axis=1)
        cover[valid, ring, :] = closed
        status[np.flatnonzero(valid)[lost], ring] = "support_unresolved"
        if lost.any() and not (status[:, ring] == "valid").any():
            empty_rings.append(int(ring))
    if (
        empty_rings
        or (status == "nonfinite").any()
        or (status == "support_unresolved").any()
    ):
        raise LoveCoverDrawError(status, tuple(empty_rings))
    return cover, status


def close_love_cover(samples: np.ndarray, valid_rings: np.ndarray) -> np.ndarray:
    """Clip negatives and close each supported draw, retaining the taxon axis.

    Scaling by the largest surviving cover avoids overflow in the positive sum
    and permits subnormal positive mass. Unsupported rings remain missing.
    Raw equation values are never modified or used to impute absent support.
    A surviving positive component that rounds to zero refuses the result.
    """
    valid_rings = _ring_mask(samples, valid_rings)
    supported = samples[:, valid_rings, :]
    if not np.isfinite(supported).all():
        raise ValidationError(
            "Supported LOVE cover must be finite before clipping",
            reason_code="nonfinite_love_cover",
        )
    positive = np.maximum(supported, 0)
    scale = positive.max(axis=2, keepdims=True)
    if np.any(scale == 0):
        raise ValidationError(
            "LOVE cover has zero positive mass after clipping",
            reason_code="zero_positive_love_cover",
        )
    with np.errstate(under="ignore"):
        scaled = positive / scale
        closed = np.asarray(scaled / scaled.sum(axis=2, keepdims=True), dtype=float)
    if np.any((positive > 0) & (closed == 0)):
        raise ValidationError(
            "LOVE positive support was lost during numerical closure",
            reason_code="positive_love_cover_unresolved",
        )
    result = np.full_like(samples, np.nan, dtype=float)
    result[:, valid_rings, :] = closed
    return result
