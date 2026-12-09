"""Prepare LOVE workflow parameters and numerical compatibility metadata."""

from __future__ import annotations

from typing import Any

import pandas as pd

from bijux_pollenomics_lra.models.configuration import (
    LoveConfig,
    LoveMethod,
    OptimizedLoveProfile,
    RegionalDrawLoveConfig,
)
from bijux_pollenomics_lra.models.validation import normalise_parameters
from bijux_pollenomics_lra.version import COMPATIBILITY_MODE


def love_compatibility_mode(config: LoveConfig | RegionalDrawLoveConfig) -> str:
    """Name the numerical LOVE equations carried into parent manifests."""
    if (
        config.method == LoveMethod.ANALYTICAL.value
        and config.analytical_cover_policy == "clip-and-renormalize"
    ):
        return "analytical-love-clip-and-renormalize"
    if (
        isinstance(config, LoveConfig)
        and config.method == LoveMethod.OPTIMIZED.value
        and config.optimized_profile == OptimizedLoveProfile.RING_TAXON_PRESERVING.value
    ):
        return OptimizedLoveProfile.RING_TAXON_PRESERVING.value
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
