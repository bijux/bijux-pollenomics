"""Shared admission requirements for paired LRA realization inputs."""

from __future__ import annotations

from typing import Any

import numpy as np

from bijux_pollenomics_lra.models.configuration import (
    SHARED_LOCAL_DRAW_PROFILE,
    LoveMethod,
    LRAConfig,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import (
    _float_array,
    _refuse_inexact_integer_counts,
)


def validate_joint_ppe_context(config: LRAConfig, regional_sample_count: int) -> None:
    """Require the paired mode that actually consumes shared PPE draws."""
    if (
        not config.couple_regional_draws
        or config.love.method != LoveMethod.ANALYTICAL.value
        or config.love.local_draw_profile != SHARED_LOCAL_DRAW_PROFILE
        or config.reveals.iterations != config.love.repeats
        or regional_sample_count != 1
    ):
        raise ValidationError(
            "Joint PPE requires coupled analytical LOVE with shared local draws, "
            "one regional sample and equal iteration and repeat counts"
        )


def validate_joint_ppe_values(
    values: Any, *, iterations: int, taxon_count: int
) -> np.ndarray:
    """Check the exact repeat-by-taxon shape and positive represented values."""
    try:
        source = np.asarray(values, dtype=object)
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            "Joint PPE draws must have shape (iterations, taxa)"
        ) from exc
    if source.shape != (iterations, taxon_count):
        raise ValidationError("Joint PPE draws must have shape (iterations, taxa)")
    try:
        _refuse_inexact_integer_counts(source.flat, "joint_ppe_draws")
    except ValidationError as exc:
        raise ValidationError(
            "joint_ppe_draws integer PPE value cannot be represented exactly"
        ) from exc
    converted = _float_array(source, "joint_ppe_draws").copy()
    if not np.isfinite(converted).all() or np.any(converted <= 0):
        raise ValidationError("Joint PPE values must be finite and positive")
    return converted
