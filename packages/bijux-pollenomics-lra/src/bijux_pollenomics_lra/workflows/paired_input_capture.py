"""Capture one bounded set of paired LRA inputs for both numerical stages."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import fields, replace

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.configuration import LoveConfig, LRAConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.workflows.reveals_input_capture import (
    _copy_value,
    _frame,
    _immutable_scalar,
    capture_reveals_inputs,
)


def capture_paired_inputs(
    local_pollen: pd.DataFrame,
    regional_pollen: pd.DataFrame,
    params: pd.DataFrame,
    rings: pd.DataFrame,
    config: LRAConfig,
    replay_candidates: object | None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, LRAConfig, object]:
    """Copy supported inputs in sequence; the capture is not an atomic instant."""
    for frame in (local_pollen, regional_pollen, params, rings):
        if type(frame) is pd.DataFrame and (
            frame.attrs
            or any(
                getattr(dtype, "metadata", None) is not None
                for dtype in (*frame.dtypes, frame.index.dtype, frame.columns.dtype)
            )
        ):
            raise ValidationError("LRA snapshot refuses DataFrame or dtype metadata")
    pending = [replay_candidates]
    visited: set[int] = set()
    while pending:
        value = pending.pop()
        if isinstance(value, np.ndarray) and value.dtype.metadata is not None:
            raise ValidationError(
                "LRA snapshot refuses replay candidate dtype metadata"
            )
        if type(value) in (list, tuple) and id(value) not in visited:
            visited.add(id(value))
            pending.extend(value)
    if type(config) is not LRAConfig or type(config.love) is not LoveConfig:
        raise ValidationError("LRA snapshot requires ordinary configuration types")
    if not _immutable_scalar(config.couple_regional_draws) or any(
        not _immutable_scalar(getattr(config.love, field.name))
        for field in fields(config.love)
        if field.name != "seed"
    ):
        raise ValidationError("LRA snapshot requires immutable configuration values")
    captured_regional, captured_params, captured_reveals, _, _ = capture_reveals_inputs(
        regional_pollen, params, config.reveals, None, None
    )
    captured_love = deepcopy(config.love)
    object.__setattr__(captured_love, "seed", _copy_value(config.love.seed))
    captured_config = replace(
        config,
        reveals=captured_reveals,
        love=captured_love,
        seed=_copy_value(config.seed),
    )
    return (
        _frame(local_pollen),
        captured_regional,
        captured_params,
        _frame(rings),
        captured_config,
        _copy_value(replay_candidates),
    )
