"""Run a bounded synthetic comparison with the maintained LOVE operator."""

from __future__ import annotations

from dataclasses import asdict
from hashlib import sha256
from importlib.resources import files
import math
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


def _example_resources() -> dict[str, bytes]:
    return {
        name: files("bijux_pollenomics_lra")
        .joinpath("resources", "data", f"{name}.json")
        .read_bytes()
        for name in ("LOVEexamplePollen", "LOVEexampleParams", "LOVEexampleRings")
    }


def compare_synthetic(
    *, changing: bool, chronology_supported: bool = True, minimum_counts: int = 100
) -> dict[str, Any]:
    """Compare count pooling with equal-duration aggregation of two inversions.

    Counts are invented; the LOVE example supplies parameters and ring geometry.
    Synthetic Gras is assumed to exclude Secale; its bundled PPE is an assumed
    response, not a validated partition or Swedish open-land definition.
    """
    if type(minimum_counts) is not int or minimum_counts < 1:
        raise ValueError("Synthetic minimum count must be a positive integer")
    first = tuple(4 * value for value in BASE)
    second = CHANGE if changing else BASE
    if chronology_supported is not True:
        return {"status": "refused", "reason": "chronology_not_supported", "rows": []}
    if min(sum(first), sum(second)) < minimum_counts:
        return {"status": "refused", "reason": "insufficient_counts", "rows": []}
    source_resources = _example_resources()
    local, regional, parameters, rings = load_love_example()
    if tuple(local.columns[1:]) != TAXA or tuple(regional.columns[1:]) != TAXA:
        raise ValueError("LOVE example taxon order changed")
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
        pooled_values = [float(value) for value in pooled_row]
        average_values = [float(value) for value in average_row]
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
                "pooled_taxa": pooled_values,
                "averaged_taxa": average_values,
                "pooled_nonfinite_taxa": sum(
                    not math.isfinite(v) for v in pooled_values
                ),
                "averaged_nonfinite_taxa": sum(
                    not math.isfinite(v) for v in average_values
                ),
                "pooled_negative_taxa": sum(v < 0 for v in pooled_values),
                "averaged_negative_taxa": sum(v < 0 for v in average_values),
            }
        )
    if _example_resources() != source_resources:
        raise ValueError("LOVE example resources changed during calculation")
    return {
        "kind": "synthetic_not_field_validation",
        "status": "computed",
        "synthetic_minimum_counts": minimum_counts,
        "windows_cal_bp_older_first": [[225, 350], [100, 225]],
        "love_input_age_label": float(local.iloc[0]["age"]),
        "regional_input_age_label": float(regional.iloc[0]["age"]),
        "window_label_scope": "synthetic_external_duration_weights_not_love_input_ages",
        "duration_weights": [0.5, 0.5],
        "count_effort_weights": [
            sum(first) / (sum(first) + sum(second)),
            sum(second) / (sum(first) + sum(second)),
        ],
        "older_counts": list(first),
        "younger_counts": list(second),
        "regional_counts": list(BASE),
        "taxa": list(TAXA),
        "synthetic_source_ids": [
            "synthetic:older-counts",
            "synthetic:younger-counts",
            "synthetic:regional-counts",
        ],
        "example_resource_sha256": {
            name: sha256(raw).hexdigest() for name, raw in source_resources.items()
        },
        "example_parameters": parameters["ppes"].to_dict(orient="records"),
        "example_rings": rings.iloc[20:22].to_dict(orient="records"),
        "love_configuration": asdict(config),
        "rows": rows,
        "limitations": (
            "Example parameters and geometry; no Swedish taxon or model admission. "
            "Synthetic Gras excludes Secale by assumption and uses the bundled Gras "
            "PPE as an assumed response; neither assumption is validated for a source taxonomy. "
            "The difference combines count-effort versus duration weighting with "
            "the inversion response; it is not a field validation."
        ),
    }
