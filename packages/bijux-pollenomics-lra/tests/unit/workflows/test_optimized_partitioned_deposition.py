"""Bind optimized ring coefficients to the actual forward consumer."""

from dataclasses import replace

import numpy as np
import pytest

from bijux_pollenomics_lra.api import ValidationError, run_love
from bijux_pollenomics_lra.dispersal.kernels import DispersalFactorK
from bijux_pollenomics_lra.reconstruction.forward import forward_deposition

from .test_paired_radial_support import _inputs, _run

PROFILE = "ordered-radial-partition-v1"


@pytest.mark.parametrize(
    "method", ["gpm neutral", "gpm unstable", "lsm unstable", "1overd"]
)
def test_real_kernels_reach_optimized_consumer_with_correct_ring_support(
    method: str,
) -> None:
    pollen, params, rings, config = _inputs()
    love = replace(config.love, distance_weighting=method, optimized_profile=PROFILE)
    cover = np.array([0.6, 0.4])
    regional = np.array([0.3, 0.7])
    result = run_love(
        pollen,
        pollen,
        params,
        rings,
        love,
        regional_cover_draws=[regional],
        replay_candidates=[cover],
    )
    actual = result.auxiliary["K"].to_numpy()
    expected = np.array(
        [
            [
                DispersalFactorK(
                    speed,
                    "peatland",
                    inner if method.startswith("gpm") else 2 * inner,
                    method,
                    outer,
                )
                for speed in params["fallspeed"]
            ]
            for inner, outer in zip(rings["inner"], rings["outer"], strict=True)
        ]
    )
    np.testing.assert_allclose(actual, expected, rtol=0, atol=0)
    fractions = result.auxiliary["terrestrial_fraction"].to_numpy()
    regional_deposition = np.sum(
        expected[1:] * regional[None, :] * fractions[1:, None], axis=0
    )
    predicted = forward_deposition(
        cover, regional_deposition, expected[:1], fractions[:1], np.ones(2)
    )
    np.testing.assert_allclose(
        result.pollen_percentages["mean"].iloc[0],
        np.round(100 * predicted.pollen_fraction, 2),
        atol=1e-10,
    )
    assert result.manifest.compatibility_mode == PROFILE


def test_paired_profile_requires_and_records_matched_support() -> None:
    pollen, params, rings, config = _inputs()
    love = replace(
        config.love, distance_weighting="gpm neutral", optimized_profile=PROFILE
    )
    with pytest.raises(ValidationError, match="matched radial support"):
        replace(
            config,
            love=love,
            reveals=replace(config.reveals, distance_weighting="gpm neutral"),
            radial_support_contract=None,
        )
    paired = replace(
        config,
        love=love,
        reveals=replace(config.reveals, distance_weighting="gpm neutral"),
    )
    result = _run(pollen, params, rings, paired)
    assert result.local.manifest.compatibility_mode == PROFILE
    assert (
        result.manifest.parameters["effective_regional_extent"][
            "declared_radial_support"
        ]["uncovered_intervals_m"]
        == []
    )


def test_finite_ring_profile_refuses_infinite_region_kernel_switch() -> None:
    pollen, params, rings, config = _inputs()
    rings.loc[2, "outer"] = 1_000_001.0
    love = replace(config.love, optimized_profile=PROFILE)
    with pytest.raises(ValidationError, match="finite-kernel cutoff"):
        run_love(
            pollen,
            pollen,
            params,
            rings,
            love,
            regional_cover_draws=[[0.5, 0.5]],
            replay_candidates=[[0.6, 0.4]],
        )
