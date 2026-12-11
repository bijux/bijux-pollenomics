"""Compare source lake output with independently integrated fitted curves."""

import math
from typing import cast

import numpy as np
import pandas as pd
import pytest
from scipy.integrate import quad
from scipy.interpolate import CubicHermiteSpline

from bijux_pollenomics_lra.api import RevealsConfig, run_reveals
from bijux_pollenomics_lra.dispersal.kernels import DispersalFactorK
from tests.reference.lake_deposition.quadrature import (
    _inner_integral,
    continuous_reference,
    controlled_grid,
)


def test_independent_inner_integral_matches_adaptive_linear_witness() -> None:
    radius, receiver = 1000.0, 250.0
    spline = CubicHermiteSpline([0.0, 2000.0], [2.0, 0.0], [-0.001, -0.001])

    def integrand(distance: float) -> float:
        cosine = (distance**2 + receiver**2 - radius**2) / (2 * distance * receiver)
        return (1 - math.acos(max(-1.0, min(1.0, cosine))) / math.pi) * 0.001

    middle = quad(integrand, radius - receiver, radius + receiver, epsabs=1e-12)[0]
    expected = middle + (radius - receiver) * 0.001
    actual = _inner_integral(spline, radius, np.array([receiver]), 512)[0]
    assert abs(actual - expected) < 1e-8


def test_source_grid_and_continuous_reference_at_threshold() -> None:
    source = cast(float, DispersalFactorK(0.03, "lake", 2000, "gpm neutral", 100_000))
    replay, full = controlled_grid(
        0.03, 2000, outer_step=10, continuous_inner_nodes=None
    )
    assert abs(source - replay) < 1e-13
    assert full < replay
    lower = continuous_reference(0.03, 2000, radial_nodes=512, distance_nodes=1024)
    higher = continuous_reference(0.03, 2000, radial_nodes=1024, distance_nodes=2048)
    assert abs(lower - higher) < 1e-6
    assert abs(source - higher) > 1e-4


@pytest.mark.parametrize("diameter", [500.0, 1999.0, 2000.0, 2001.0, 10000.0])
@pytest.mark.parametrize("speed", [0.01, 0.03, 0.06])
def test_controlled_grid_replays_source_across_reported_scenarios(
    diameter: float, speed: float
) -> None:
    step = 10.0 if diameter >= 2000 else 2.0
    actual = cast(
        float, DispersalFactorK(speed, "lake", diameter, "gpm neutral", 100_000)
    )
    replay, _ = controlled_grid(
        speed, diameter, outer_step=step, continuous_inner_nodes=None
    )
    assert abs(actual - replay) < 1e-13


def test_source_factor_comparison_reaches_reveals_output() -> None:
    pollen = pd.DataFrame({"coordinate": [1], "A": [30], "B": [40], "C": [30]})
    params = pd.DataFrame(
        {
            "Taxon": ["A", "B", "C"],
            "ppe": [1.0, 1.0, 1.0],
            "ppe.error": [0.0, 0.0, 0.0],
            "fallspeed": [0.01, 0.03, 0.06],
        }
    )
    result = run_reveals(
        pollen,
        params,
        RevealsConfig(
            "lake",
            2000,
            distance_weighting="gpm neutral",
            iterations=2,
            stochastic=False,
        ),
    )
    weights = np.array([30.0, 40.0, 30.0]) / result.deposition.to_numpy()
    expected = weights / weights.sum() * 100
    np.testing.assert_allclose(
        result.table[["A.mean", "B.mean", "C.mean"]].iloc[0],
        expected,
        atol=0.00051,
        rtol=0,
    )
    np.testing.assert_array_equal(
        result.table[["A.mean", "B.mean", "C.mean"]].iloc[0],
        [10.639, 21.676, 67.684],
    )


@pytest.mark.parametrize(
    ("diameter", "expected"),
    [
        (1999.0, [10.7639, 21.8493, 67.3869]),
        (2000.0, [10.7629, 21.8482, 67.3888]),
        (2001.0, [10.7620, 21.8472, 67.3908]),
    ],
)
def test_reported_continuous_cover_uses_high_resolution_factors(
    diameter: float, expected: list[float]
) -> None:
    factors = np.array(
        [
            continuous_reference(
                speed, diameter, radial_nodes=1024, distance_nodes=2048
            )
            for speed in (0.01, 0.03, 0.06)
        ]
    )
    weights = np.array([30.0, 40.0, 30.0]) / factors
    np.testing.assert_allclose(
        100 * weights / weights.sum(), expected, atol=0.00005, rtol=0
    )
