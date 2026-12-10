"""Require every supplied regional draw to have a corresponding LOVE repeat."""

from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.analytical import LOVEr
from bijux_pollenomics_lra.reconstruction.optimized import LOVEoptim


def _inputs() -> tuple[pd.DataFrame, dict[str, Any], pd.DataFrame]:
    pollen = pd.DataFrame({"age": [0], "A": [9], "B": [1]})
    parameters = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "ppe": [1.0, 1.0],
            "ppe.error": [0.0, 0.0],
            "fallspeed": [0.02, 0.03],
        }
    )
    inner = np.array([20.0, 40.0, 100.0, 500.0])
    outer = np.array([40.0, 100.0, 500.0, 100000.0])
    area = np.pi * (outer**2 - inner**2)
    rings = pd.DataFrame(
        {
            "inner": inner,
            "outer": outer,
            "mean": (inner + outer) / 2,
            "ring": area,
            "terrestrial": area * [0.0, 0.7, 0.9, 0.6],
        }
    )
    config = {
        "ppes": parameters,
        "fallspeed": parameters[["Taxon", "fallspeed"]],
        "dBasinLocal": 10.0,
        "dBasinRegional": 100,
        "tBasinRegional": "lake",
        "dwm": "lsm unstable",
        "error": False,
    }
    return pollen, config, rings


def _run(method: str, draws: object, repeats: int) -> np.ndarray:
    pollen, config, rings = _inputs()
    if method == "analytical":
        return LOVEr(
            pollen,
            pollen,
            config,
            rings,
            2,
            repeats=repeats,
            stochastic=False,
            rng=42,
            regional_cover_draws=draws,
            return_samples=True,
        )["samples"]
    return LOVEoptim(
        pollen,
        pollen,
        config,
        rings,
        2,
        repeats=repeats,
        stochastic=False,
        rng=42,
        regional_cover_draws=draws,
        return_samples=True,
        itermax=10,
    )["cover_samples"]


@pytest.mark.parametrize("method", ["analytical", "optimized"])
@pytest.mark.parametrize(
    "draws,repeats", [([[0.5, 0.5], [0.1, 0.9]], 1), ([[0.5, 0.5]], 2)]
)
def test_regional_draw_count_must_match_repeats(
    method: str, draws: object, repeats: int
) -> None:
    with pytest.raises(ValidationError, match="regional_cover_draws.*shape"):
        _run(method, draws, repeats)


@pytest.mark.parametrize("method", ["analytical", "optimized"])
def test_single_draw_vector_keeps_existing_numerical_behavior(method: str) -> None:
    vector = _run(method, [0.5, 0.5], 1)
    matrix = _run(method, [[0.5, 0.5]], 1)
    np.testing.assert_array_equal(vector, matrix)


@pytest.mark.parametrize("method", ["analytical", "optimized"])
def test_each_matching_regional_draw_produces_a_repeat(method: str) -> None:
    result = _run(method, [[0.5, 0.5], [0.1, 0.9]], 2)
    assert result.shape == (2, 2, 2)
    assert np.isfinite(result[:, 1, :]).all()
