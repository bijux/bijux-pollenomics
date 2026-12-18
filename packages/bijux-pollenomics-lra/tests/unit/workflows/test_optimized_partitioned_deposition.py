"""Bind optimized ring coefficients to the actual forward consumer."""

from dataclasses import replace
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import ValidationError, run_love
from bijux_pollenomics_lra.dispersal.kernels import DispersalFactorK
from bijux_pollenomics_lra.reconstruction.forward import forward_deposition
from bijux_pollenomics_lra.reconstruction import optimized

from .test_paired_radial_support import _inputs, _run

PROFILE = "ordered-radial-partition-v1"


@pytest.mark.parametrize(
    "method",
    ["gpm neutral", "gpm unstable", "lsm unstable", "lsm unstable low", "1overd"],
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


def test_zero_land_ring_has_an_explicit_disposition(tmp_path: Path) -> None:
    pollen, params, rings, config = _inputs()
    rings.loc[0, "terrestrial"] = 0.0
    love = replace(config.love, max_ring=2, optimized_profile=PROFILE)
    result = run_love(
        pollen,
        pollen,
        params,
        rings,
        love,
        regional_cover_draws=[[0.5, 0.5]],
        replay_candidates=[[0.6, 0.4]],
    )
    statuses = result.manifest.parameters["local_support_by_ring"]
    assert statuses == [
        {
            "output_ring_index": 1,
            "status": "not_run",
            "reason": "zero_local_terrestrial_support",
        },
        {"output_ring_index": 2, "status": "evaluated", "reason": None},
    ]
    assert result.cover["mean"].iloc[0].isna().all()
    assert result.cover["mean"].iloc[1].notna().all()
    saved = json.loads(
        (result.write(tmp_path / "love") / "run_manifest.json").read_text()
    )
    assert saved["parameters"]["local_support_by_ring"] == statuses


def test_all_zero_local_land_is_refused() -> None:
    pollen, params, rings, config = _inputs()
    rings.loc[:1, "terrestrial"] = 0.0
    love = replace(config.love, max_ring=2, optimized_profile=PROFILE)
    with pytest.raises(ValidationError) as error:
        run_love(
            pollen,
            pollen,
            params,
            rings,
            love,
            regional_cover_draws=[[0.5, 0.5]],
            replay_candidates=[[0.6, 0.4]],
        )
    assert error.value.reason_code == "no_valid_local_rings"


def test_empty_regional_land_contributes_exactly_zero() -> None:
    pollen, params, rings, config = _inputs()
    params["ppe"] = [2.0, 0.5]
    rings.loc[1:, "terrestrial"] = 0.0
    love = replace(config.love, optimized_profile=PROFILE)
    result = run_love(
        pollen,
        pollen,
        params,
        rings,
        love,
        regional_cover_draws=[[0.3, 0.7]],
        replay_candidates=[[0.6, 0.4]],
    )
    k = result.auxiliary["K"].to_numpy()[0]
    local = np.array([0.6, 0.4]) * np.array([2.0, 0.5]) * k
    expected = np.round(100 * local / local.sum(), 2)
    np.testing.assert_allclose(
        result.pollen_percentages["mean"].iloc[0], expected, atol=1e-10
    )
    assert (result.auxiliary["terrestrial_fraction"].to_numpy()[1:] == 0).all()


@pytest.mark.parametrize("zero_land", [False, True])
def test_each_optimized_output_accounts_for_local_and_regional_rings(
    zero_land: bool,
) -> None:
    pollen, params, rings, config = _inputs()
    params["ppe"] = [2.0, 0.5]
    params["fallspeed"] = [0.02, 0.03]
    rings["terrestrial"] = rings["ring"] * [0.2, 0.5, 0.9]
    if zero_land:
        rings.loc[1, "terrestrial"] = 0.0
    love = replace(
        config.love,
        max_ring=2,
        distance_weighting="gpm neutral",
        optimized_profile=PROFILE,
    )
    candidate = np.array([0.6, 0.4])
    regional = np.array([0.3, 0.7])
    result = run_love(
        pollen,
        pollen,
        params,
        rings,
        love,
        regional_cover_draws=[regional],
        replay_candidates=[candidate],
    )
    kernels = result.auxiliary["K"].to_numpy()
    fractions = result.auxiliary["terrestrial_fraction"].to_numpy()
    for i in range(2):
        local_mass = [
            candidate[t]
            * params["ppe"].iloc[t]
            * sum(kernels[j, t] * fractions[j] for j in range(i + 1))
            for t in range(2)
        ]
        regional_mass = [
            regional[t]
            * params["ppe"].iloc[t]
            * sum(kernels[j, t] * fractions[j] for j in range(i + 1, 3))
            for t in range(2)
        ]
        total = [local_mass[t] + regional_mass[t] for t in range(2)]
        expected = [100 * value / sum(total) for value in total]
        np.testing.assert_allclose(
            result.pollen_percentages["mean"].iloc[i],
            np.round(expected, 2),
            atol=1e-10,
        )
    if zero_land:
        assert fractions[1] == 0
        assert all(value > 0 for value in regional_mass)


@pytest.mark.parametrize("invalid", [0.0, -1.0, np.nan, np.inf])
def test_partitioned_optimized_refuses_invalid_supported_kernel(
    invalid: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    pollen, params, rings, config = _inputs()

    def bad_kernel(
        radii: pd.DataFrame, parameters: object, **kwargs: object
    ) -> pd.DataFrame:
        values = np.ones((len(rings), len(params)))
        values[0, 0] = invalid
        return pd.DataFrame(values)

    monkeypatch.setattr(optimized, "calK", bad_kernel)
    love = replace(config.love, optimized_profile=PROFILE)
    with pytest.raises(ValidationError, match="deposition factors"):
        run_love(
            pollen,
            pollen,
            params,
            rings,
            love,
            regional_cover_draws=[[0.5, 0.5]],
            replay_candidates=[[0.6, 0.4]],
        )
