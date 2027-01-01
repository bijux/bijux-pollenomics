"""Declared stage-specific pollen representations in actual paired LRA."""

from dataclasses import replace
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    LoveConfig,
    LRAConfig,
    RevealsConfig,
    ValidationError,
    run_love,
    run_lra,
    run_reveals,
)
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import paired

COUNT = "fixed-total-counts-v1"
PERCENT = "percentage-composition-v1"


def _inputs() -> tuple[
    pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, LRAConfig
]:
    local, regional, source, rings = load_love_example()
    local = local.iloc[:, :4].copy()
    regional = regional.iloc[:, :4].copy()
    local.iloc[0, 1:] = [5, 3, 0]
    regional.iloc[0, 1:] = [5, 3, 0]
    params = source["ppes"].iloc[:3].copy()
    config = LRAConfig(
        RevealsConfig("lake", 300, iterations=2, stochastic=False, retain_samples=True),
        LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            10,
            repeats=2,
            stochastic=False,
            retain_samples=True,
            local_draw_profile="shared-local-repeat-v1",
        ),
    )
    return local, regional, params, rings, config


@pytest.mark.parametrize(
    "regional_contract,local_contract", [(COUNT, PERCENT), (PERCENT, COUNT)]
)
def test_paired_stage_draws_reach_real_consumers(
    regional_contract: str, local_contract: str
) -> None:
    local, regional, params, rings, config = _inputs()
    regional_draws = (
        np.array([[[5, 3, 0], [4, 4, 0]]])
        if regional_contract == COUNT
        else np.array([[[20, 30, 50], [40, 30, 30]]])
    )
    local_draws = (
        np.array([[5, 3, 0], [4, 4, 0]])
        if local_contract == COUNT
        else np.array([[20, 30, 50], [40, 30, 30]])
    )
    result = run_lra(
        local,
        regional,
        params,
        rings,
        config,
        input_ownership="snapshot",
        regional_pollen_draws=regional_draws,
        regional_pollen_contract=regional_contract,
        local_pollen_draws=local_draws,
        local_pollen_contract=local_contract,
    )
    direct_regional = run_reveals(
        regional,
        params,
        config.reveals,
        pollen_draws=regional_draws,
        input_ownership="snapshot",
        supplied_pollen_contract=regional_contract,
    )
    assert result.regional.samples is not None and direct_regional.samples is not None
    np.testing.assert_array_equal(result.regional.samples, direct_regional.samples)
    direct_local = run_love(
        local,
        regional,
        params,
        rings,
        config.love,
        regional_cover_draws=direct_regional.samples[0] / 100,
        local_count_draws=local_draws,
        input_ownership="snapshot",
        supplied_pollen_contract=local_contract,
    )
    pd.testing.assert_frame_equal(
        result.local.cover["mean"], direct_local.cover["mean"]
    )
    assert result.local.samples.keys() == direct_local.samples.keys()
    assert result.local.samples
    for name in result.local.samples:
        np.testing.assert_array_equal(
            result.local.samples[name], direct_local.samples[name]
        )
    assert result.manifest.parameters["regional_pollen_contract"] == regional_contract
    assert result.manifest.parameters["local_pollen_contract"] == local_contract
    assert (
        result.regional.manifest.parameters["supplied_pollen_contract"]
        == regional_contract
    )
    assert (
        result.local.manifest.parameters["supplied_pollen_contract"] == local_contract
    )
    assert result.manifest.inputs["regional_pollen_draws"] == sha256_object(
        regional_draws
    )
    assert result.manifest.inputs["local_pollen_draws"] == sha256_object(local_draws)


def test_snapshot_captures_both_stages_before_either_runs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings, config = _inputs()
    regional_draws = np.array([[[20, 30, 50], [40, 30, 30]]])
    local_draws = np.array([[20, 30, 50], [40, 30, 30]])
    expected = run_lra(
        local,
        regional,
        params,
        rings,
        config,
        input_ownership="snapshot",
        regional_pollen_draws=regional_draws.copy(),
        regional_pollen_contract=PERCENT,
        local_pollen_draws=local_draws.copy(),
        local_pollen_contract=PERCENT,
    )
    original = run_reveals

    def mutate(*args: Any, **kwargs: Any) -> Any:
        regional_draws[:] = 0
        local_draws[:] = 0
        return original(*args, **kwargs)

    monkeypatch.setattr(paired, "run_reveals", mutate)
    result = run_lra(
        local,
        regional,
        params,
        rings,
        config,
        input_ownership="snapshot",
        regional_pollen_draws=regional_draws,
        regional_pollen_contract=PERCENT,
        local_pollen_draws=local_draws,
        local_pollen_contract=PERCENT,
    )
    assert result.manifest.inputs == expected.manifest.inputs
    assert result.regional.samples is not None and expected.regional.samples is not None
    np.testing.assert_array_equal(result.regional.samples, expected.regional.samples)
    pd.testing.assert_frame_equal(
        result.local.cover["mean"], expected.local.cover["mean"]
    )


def test_handoff_still_consumes_regional_draws_when_samples_not_retained() -> None:
    local, regional, params, rings, config = _inputs()
    regional_draws = np.array([[[20, 30, 50], [40, 30, 30]]])
    local_draws = np.array([[5, 3, 0], [4, 4, 0]])
    arguments: dict[str, Any] = {
        "input_ownership": "snapshot",
        "regional_pollen_draws": regional_draws,
        "regional_pollen_contract": PERCENT,
        "local_pollen_draws": local_draws,
        "local_pollen_contract": COUNT,
    }
    retained = run_lra(local, regional, params, rings, config, **arguments)
    hidden = run_lra(
        local,
        regional,
        params,
        rings,
        replace(config, reveals=replace(config.reveals, retain_samples=False)),
        **arguments,
    )
    assert retained.regional.samples is not None and hidden.regional.samples is None
    pd.testing.assert_frame_equal(
        hidden.local.cover["mean"], retained.local.cover["mean"]
    )
    assert hidden.regional.manifest.parameters["supplied_pollen_contract"] == PERCENT


def test_paired_refuses_missing_contract_borrowed_and_invalid_stage() -> None:
    local, regional, params, rings, config = _inputs()
    draws = np.array([[[20, 30, 50], [40, 30, 30]]])
    with pytest.raises(ValidationError, match="declaration"):
        run_lra(
            local,
            regional,
            params,
            rings,
            config,
            input_ownership="snapshot",
            regional_pollen_draws=draws,
        )
    with pytest.raises(ValidationError, match="snapshot"):
        run_lra(
            local,
            regional,
            params,
            rings,
            config,
            regional_pollen_draws=draws,
            regional_pollen_contract=PERCENT,
        )
    with pytest.raises(ValidationError, match="coupled"):
        run_lra(
            local,
            regional,
            params,
            rings,
            replace(config, couple_regional_draws=False),
            input_ownership="snapshot",
            regional_pollen_draws=draws,
            regional_pollen_contract=PERCENT,
        )
    with pytest.raises(ValidationError, match="sum to 100"):
        run_lra(
            local,
            regional,
            params,
            rings,
            config,
            input_ownership="snapshot",
            regional_pollen_draws=np.array([[[20, 30, 49], [40, 30, 30]]]),
            regional_pollen_contract=PERCENT,
        )
    with pytest.raises(ValidationError, match="unsupported taxon"):
        run_lra(
            local,
            regional,
            params,
            rings,
            config,
            input_ownership="snapshot",
            local_pollen_draws=np.array([[4, 3, 1], [5, 3, 0]]),
            local_pollen_contract=COUNT,
        )


def test_paired_handoff_preserves_order_and_draw_specific_background() -> None:
    local, regional, params, rings, config = _inputs()
    regional_draws = np.array([[[20, 30, 50], [40, 30, 30]]])
    local_draws = np.array([[5, 3, 0], [4, 4, 0]])
    arguments = {
        "input_ownership": "snapshot",
        "regional_pollen_draws": regional_draws,
        "regional_pollen_contract": PERCENT,
        "local_pollen_draws": local_draws,
        "local_pollen_contract": COUNT,
    }
    result = run_lra(local, regional, params, rings, config, **arguments)
    assert result.regional.samples is not None
    handoff = result.regional.samples[0] / 100
    direct = run_love(
        local,
        regional,
        params,
        rings,
        config.love,
        regional_cover_draws=handoff,
        local_count_draws=local_draws,
        input_ownership="snapshot",
        supplied_pollen_contract=COUNT,
    )
    altered = run_love(
        local,
        regional,
        params,
        rings,
        config.love,
        regional_cover_draws=handoff[::-1].copy(),
        local_count_draws=local_draws,
        input_ownership="snapshot",
        supplied_pollen_contract=COUNT,
    )
    np.testing.assert_array_equal(
        result.local.samples["cover"], direct.samples["cover"]
    )
    assert not np.array_equal(
        direct.samples["cover"], altered.samples["cover"], equal_nan=True
    )
    mismatched = regional[[regional.columns[0], *reversed(regional.columns[1:])]]
    with pytest.raises(ValidationError, match="taxa|taxon"):
        run_lra(local, mismatched, params, rings, config, **arguments)
