"""Bind LOVE outputs to ordered ring identities and retained metre geometry."""

from __future__ import annotations

from typing import Any, TypeVar, cast

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.results import LoveResult

_Frame = TypeVar("_Frame", bound="pd.DataFrame | pd.Series[Any]")


def bind_ring_identities(
    result: LoveResult, rings: pd.DataFrame, maximum: int, repeats: int
) -> LoveResult:
    """Label existing positional axes before sealing the result content."""
    ids = [f"ring_{i + 1}" for i in range(len(rings))]
    evaluated = ids[:maximum]

    def indexed(value: _Frame, axis: list[str]) -> _Frame:
        if len(value) != len(axis):
            raise ValidationError(
                "LOVE ring result axis differs from admitted geometry"
            )
        copy = value.copy()
        copy.index = pd.Index(axis, name="ring_id")
        return cast(_Frame, copy)

    result.cover = {
        name: indexed(frame, evaluated) for name, frame in result.cover.items()
    }
    result.pollen_percentages = {
        name: indexed(frame, evaluated)
        for name, frame in result.pollen_percentages.items()
    }
    if result.outlier is not None:
        result.outlier = indexed(result.outlier, evaluated)
    if result.outlier_quantile is not None:
        result.outlier_quantile = indexed(result.outlier_quantile, evaluated)
    if result.objective_values is not None:
        result.objective_values = indexed(result.objective_values, evaluated)
    auxiliary = dict(result.auxiliary)
    for name in (
        "Kreg",
        "Kloc",
        "valid_ring",
        "raw_outlier_draw_accounting",
        "raw_mean_cell_status",
        "raw_cover_mean",
        "raw_cover_q10",
        "raw_cover_q90",
        "raw_cover_sd",
    ):
        if name in auxiliary:
            auxiliary[name] = indexed(auxiliary[name], evaluated)
    for name in ("K", "terrestrial_fraction"):
        if name in auxiliary:
            auxiliary[name] = indexed(auxiliary[name], ids)
    geometry = rings[["inner", "outer", "mean"]].astype(float).copy()
    geometry.columns = ["inner_m", "outer_m", "mean_m"]
    geometry.index = pd.Index(ids, name="ring_id")
    geometry["within_max_ring"] = [i < maximum for i in range(len(ids))]
    auxiliary["ring_geometry"] = geometry
    if result.method == "optimized":
        terrestrial = auxiliary["terrestrial_fraction"].to_numpy(dtype=float)
        attempted = [
            name for i, name in enumerate(evaluated) if np.sum(terrestrial[: i + 1]) > 0
        ]
        if len(result.diagnostics) != len(attempted) * repeats:
            raise ValidationError(
                "LOVE optimizer diagnostics differ from ring and repeat axes"
            )
        auxiliary["optimizer_axis"] = pd.DataFrame(
            {
                "repeat": [i + 1 for i in range(repeats) for _ in attempted],
                "ring_id": attempted * repeats,
            }
        )
    result.auxiliary = auxiliary
    return result
