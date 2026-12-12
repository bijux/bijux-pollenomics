"""Capture standalone LOVE inputs while preserving authenticated draw linkage."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import fields

import pandas as pd

from bijux_pollenomics_lra.models.configuration import (
    SHARED_LOCAL_DRAW_PROFILE,
    LoveConfig,
    RegionalDrawLoveConfig,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.regional_draw_source import RegionalCoverDrawSource
from bijux_pollenomics_lra.workflows.reveals_input_capture import (
    _copy_value,
    _frame,
    _immutable_scalar,
    reject_capture_metadata,
)


def capture_love_inputs(
    local_pollen: pd.DataFrame,
    regional_pollen: pd.DataFrame | None,
    params: pd.DataFrame,
    rings: pd.DataFrame,
    config: LoveConfig | RegionalDrawLoveConfig,
    replay_candidates: object | None,
    regional_cover_draws: object | None,
    local_ppe_draws: object | None,
    local_count_draws: object | None,
    draw_source: RegionalCoverDrawSource | None,
) -> tuple[
    pd.DataFrame,
    pd.DataFrame | None,
    pd.DataFrame,
    pd.DataFrame,
    LoveConfig | RegionalDrawLoveConfig,
    object | None,
    object | None,
    object | None,
    object | None,
]:
    """Copy supported inputs sequentially; this is not an atomic capture."""
    if type(config) not in (LoveConfig, RegionalDrawLoveConfig):
        raise ValidationError("LOVE snapshot requires an ordinary configuration")
    if any(
        not _immutable_scalar(getattr(config, field.name))
        for field in fields(config)
        if field.name != "seed"
    ):
        raise ValidationError("LOVE snapshot requires immutable configuration values")
    if draw_source is not None and (
        type(draw_source) is not RegionalCoverDrawSource
        or regional_cover_draws is not draw_source.values
    ):
        raise ValidationError(
            "LOVE snapshot requires the exact authenticated draw source"
        )
    if draw_source is not None and any(
        type(value) is not str
        for value in (
            draw_source.bin_id,
            draw_source.parent_manifest_sha256,
            draw_source.draw_member_sha256,
            draw_source.selected_tensor_sha256,
            *draw_source.taxon_ids,
            *draw_source.regional_site_ids,
            *draw_source.eligible_site_ids,
        )
    ):
        raise ValidationError("LOVE snapshot requires ordinary draw source identifiers")
    if draw_source is not None and not all(
        _immutable_scalar(value)
        for value in (draw_source.younger_bp, draw_source.older_bp)
    ):
        raise ValidationError("LOVE snapshot requires immutable draw source bounds")
    reject_capture_metadata(
        (
            local_pollen,
            regional_pollen,
            params,
            rings,
            local_ppe_draws,
            local_count_draws,
        ),
        (replay_candidates, regional_cover_draws, local_ppe_draws, local_count_draws),
    )

    def capture_local_draw(value: object) -> object:
        if (
            config.method == "analytical"
            and config.local_draw_profile == SHARED_LOCAL_DRAW_PROFILE
            and type(value) is pd.DataFrame
        ):
            return _frame(value)
        return _copy_value(value)

    captured_config = deepcopy(config)
    object.__setattr__(captured_config, "seed", _copy_value(config.seed))
    return (
        _frame(local_pollen),
        None if regional_pollen is None else _frame(regional_pollen),
        _frame(params),
        _frame(rings),
        captured_config,
        _copy_value(replay_candidates),
        draw_source.values
        if draw_source is not None
        else _copy_value(regional_cover_draws),
        capture_local_draw(local_ppe_draws),
        capture_local_draw(local_count_draws),
    )
