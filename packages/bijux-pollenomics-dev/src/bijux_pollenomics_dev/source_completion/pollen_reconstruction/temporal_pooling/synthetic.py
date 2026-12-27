"""Run a bounded synthetic comparison with the maintained LOVE operator."""

from __future__ import annotations

from typing import Any

from bijux_pollenomics_lra.api import LoveConfig, run_love
from bijux_pollenomics_lra.resources.examples import load_love_example

TAXA = (
    "Alnus",
    "Betula",
    "Corylus",
    "Fagus",
    "Fraxinus",
    "Pinus",
    "Tilia",
    "Ulmus",
    "Gras",
    "Secale",
)
BASE = (50, 400, 50, 80, 10, 300, 10, 10, 50, 40)
CHANGE = (50, 450, 50, 80, 10, 260, 10, 10, 40, 40)


def compare_synthetic(*, changing: bool) -> dict[str, Any]:
    """Compare count pooling with equal-duration aggregation of two inversions.

    Counts are invented; the LOVE example supplies parameters and ring geometry.
    Gras and Secale define only this synthetic open-land proxy, not Swedish OL.
    """
    local, regional, parameters, rings = load_love_example()
    if tuple(local.columns[1:]) != TAXA or tuple(regional.columns[1:]) != TAXA:
        raise ValueError("LOVE example taxon order changed")
    first = tuple(4 * value for value in BASE)
    second = CHANGE if changing else BASE
    pooled = tuple(a + b for a, b in zip(first, second, strict=True))
    regional.loc[:, list(TAXA)] = BASE
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        2,
        repeats=2,
        stochastic=False,
        analytical_cover_policy="source-raw",
    )

    def solve(counts: tuple[int, ...]) -> Any:
        data = local.copy(deep=True)
        data.loc[:, list(TAXA)] = counts
        result = run_love(data, regional, parameters["ppes"], rings.iloc[20:22], config)
        return result.cover["mean"]

    older, younger, combined = solve(first), solve(second), solve(pooled)
    averaged = (older + younger) / 2
    rows = []
    for index in range(len(combined)):
        pooled_row = combined.iloc[index]
        average_row = averaged.iloc[index]
        rows.append(
            {
                "ring_mean_m": float(rings.iloc[20 + index]["mean"]),
                "pooled_synthetic_open": float(
                    pooled_row["Gras"] + pooled_row["Secale"]
                ),
                "averaged_synthetic_open": float(
                    average_row["Gras"] + average_row["Secale"]
                ),
                "pooled_cereal": float(pooled_row["Secale"]),
                "averaged_cereal": float(average_row["Secale"]),
                "pooled_taxa": [float(value) for value in pooled_row],
                "averaged_taxa": [float(value) for value in average_row],
            }
        )
    return {
        "kind": "synthetic_not_field_validation",
        "windows_cal_bp_older_first": [[225, 350], [100, 225]],
        "duration_weights": [0.5, 0.5],
        "older_counts": list(first),
        "younger_counts": list(second),
        "regional_counts": list(BASE),
        "taxa": list(TAXA),
        "rows": rows,
        "limitations": "Example parameters and geometry; no Swedish taxon or model admission.",
    }
