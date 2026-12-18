"""Prepare LOVE workflow parameters and numerical compatibility metadata."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pandas as pd

from bijux_pollenomics_lra.models.configuration import (
    LoveConfig,
    LoveMethod,
    OptimizedLoveProfile,
    PARTITIONED_ANALYTICAL_DEPOSITION,
    RegionalDrawLoveConfig,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.regional_draw_source import (
    RegionalCoverDrawSource,
    regional_parameter_sha256,
)
from bijux_pollenomics_lra.models.validation import (
    LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
    normalise_parameters,
    vector,
)
from bijux_pollenomics_lra.version import COMPATIBILITY_MODE


def _prepare_regional_table(
    regional_pollen: pd.DataFrame | None,
    config: LoveConfig | RegionalDrawLoveConfig,
    draw_source: RegionalCoverDrawSource | None,
    frame_fn: Callable[[Any, str], pd.DataFrame],
) -> pd.DataFrame | None:
    """Enforce regional ownership before preparing LOVE inputs."""
    if isinstance(config, RegionalDrawLoveConfig) and draw_source is None:
        raise ValidationError(
            "RegionalDrawLoveConfig is valid only for authenticated draw-only LOVE",
            reason_code="invalid_draw_only_love",
        )
    if regional_pollen is None and draw_source is None:
        raise ValidationError(
            "Regional pollen is required outside draw-only LOVE",
            reason_code="regional_pollen_required",
        )
    return (
        None
        if regional_pollen is None
        else frame_fn(regional_pollen, "regional_pollen")
    )


def _validate_draw_only_inputs(
    draw_source: RegionalCoverDrawSource | None,
    regional_table: pd.DataFrame | None,
    params: pd.DataFrame,
    config: LoveConfig | RegionalDrawLoveConfig,
    local_site_id: str | None,
    local_sample_id: str | None,
    taxa: list[str],
    regional_cover_draws: object | None,
    frame_fn: Callable[[Any, str], pd.DataFrame],
) -> None:
    """Validate the named source and parameter axis for draw-only LOVE."""
    if draw_source is None:
        return
    if (
        regional_table is not None
        or not isinstance(config, RegionalDrawLoveConfig)
        or not isinstance(local_site_id, str)
        or not local_site_id.strip()
        or not isinstance(local_sample_id, str)
        or not local_sample_id.strip()
        or config.method != "analytical"
        or config.distance_weighting != "gpm neutral"
        or config.fall_speed_profile != LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE
        or tuple(taxa) != draw_source.taxon_ids
        or regional_cover_draws is not draw_source.values
    ):
        raise ValidationError(
            "Draw-only LOVE requires the named analytical profile and exact taxon axis",
            reason_code="invalid_draw_only_love",
        )
    ordered_params = frame_fn(params, "draw_only_params")
    normalized = normalise_parameters(
        ordered_params,
        fall_speed_profile=config.fall_speed_profile,
        distance_weighting=config.distance_weighting,
    )
    if tuple(normalized.index) != draw_source.taxon_ids:
        raise ValidationError(
            "Draw-only PPE rows must match source taxon order exactly",
            reason_code="draw_only_ppe_axis_mismatch",
        )
    if draw_source.regional_parameter_sha256 is None:
        raise ValidationError(
            "Regional source does not declare a nominal parameter identity",
            reason_code="regional_parameter_identity_missing",
        )
    actual = regional_parameter_sha256(
        tuple(taxa),
        vector(normalized["ppe"], "ppe", positive=True),
        vector(normalized["fallspeed"], "fallspeed", positive=True),
    )
    if actual != draw_source.regional_parameter_sha256:
        raise ValidationError(
            "LOVE nominal PPE or fall speed differs from the regional source",
            reason_code="regional_parameter_identity_mismatch",
        )


def love_compatibility_mode(config: LoveConfig | RegionalDrawLoveConfig) -> str:
    """Name the numerical LOVE equations carried into parent manifests."""
    if (
        config.method == LoveMethod.ANALYTICAL.value
        and config.analytical_deposition_profile == PARTITIONED_ANALYTICAL_DEPOSITION
    ):
        return f"analytical-love-{config.analytical_cover_policy}-ordered-radial-partition-v1"
    if (
        config.method == LoveMethod.ANALYTICAL.value
        and config.analytical_deposition_profile == "finite-positive-v1"
    ):
        return f"analytical-love-{config.analytical_cover_policy}-finite-positive-deposition-v1"
    if (
        config.method == LoveMethod.ANALYTICAL.value
        and config.analytical_cover_policy == "clip-and-renormalize"
    ):
        return "analytical-love-clip-and-renormalize"
    if (
        isinstance(config, LoveConfig)
        and config.method == LoveMethod.OPTIMIZED.value
        and config.optimized_profile
        in {
            OptimizedLoveProfile.RING_TAXON_PRESERVING.value,
            OptimizedLoveProfile.ORDERED_RADIAL_PARTITION.value,
        }
    ):
        return config.optimized_profile
    return COMPATIBILITY_MODE


def _prepare_love_params(
    params: pd.DataFrame,
    taxa: list[str],
    config: LoveConfig | RegionalDrawLoveConfig,
) -> dict[str, Any]:
    table = normalise_parameters(
        params,
        taxa,
        fall_speed_profile=config.fall_speed_profile,
        distance_weighting=config.distance_weighting,
    )
    ppes = table.reset_index().rename(columns={table.index.name or "index": "Taxon"})
    # reset_index uses "index" if the index had no explicit name.
    if "Taxon" not in ppes.columns:
        ppes = ppes.rename(columns={ppes.columns[0]: "Taxon"})
    fallspeed = ppes[["Taxon", "fallspeed"]].copy(deep=True)
    result = {
        "ppes": ppes,
        "fallspeed": fallspeed,
        "dBasinLocal": config.local_basin_diameter_m,
        "tBasinLocal": "lake",
        "dwm": config.distance_weighting,
        "fall_speed_profile": config.fall_speed_profile,
        "repeats": config.repeats,
        "error": bool(config.ppe_error),
    }
    if isinstance(config, LoveConfig):
        result.update(
            dBasinRegional=config.regional_basin_diameter_m,
            tBasinRegional=config.regional_basin_type,
            tBasin=config.regional_basin_type,
        )
    return result
