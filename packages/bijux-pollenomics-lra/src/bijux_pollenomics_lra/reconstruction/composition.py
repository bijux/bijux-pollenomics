"""Declared nonnegative compositions derived from raw analytical LOVE draws."""

from __future__ import annotations

import numpy as np

from bijux_pollenomics_lra.models.errors import ValidationError


class LoveCoverDrawError(ValidationError):
    """A cover population cannot be summarized safely; retain draw statuses."""

    def __init__(self, status: np.ndarray, empty_rings: tuple[int, ...]) -> None:
        self.draw_status = status.copy()
        self.empty_ring_indices = empty_rings
        if empty_rings:
            message = (
                f"LOVE rings {empty_rings} have no valid cover draws after clipping"
            )
            reason = "no_valid_love_cover_draws"
        else:
            message = "LOVE cover contains nonfinite draw vectors"
            reason = "nonfinite_love_cover"
        super().__init__(message, reason_code=reason)


def condition_love_cover(
    samples: np.ndarray, valid_rings: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Close complete draw vectors per ring and retain a status for each attempt.

    Summaries of each supported ring must use the same valid draws for every
    taxon. Different rings may have different conditioning populations.
    """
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
        scaled = positive[valid] / scales[valid, None]
        cover[valid, ring, :] = scaled / scaled.sum(axis=1, keepdims=True)
    if empty_rings or (status == "nonfinite").any():
        raise LoveCoverDrawError(status, tuple(empty_rings))
    return cover, status


def close_love_cover(samples: np.ndarray, valid_rings: np.ndarray) -> np.ndarray:
    """Clip negatives and close each supported draw, retaining the taxon axis.

    Scaling by the largest surviving cover avoids overflow in the positive sum
    and permits subnormal positive mass. Unsupported rings remain missing.
    Raw equation values are never modified or used to impute absent support.
    """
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
    scaled = positive / scale
    result = np.full_like(samples, np.nan, dtype=float)
    result[:, valid_rings, :] = scaled / scaled.sum(axis=2, keepdims=True)
    return result
