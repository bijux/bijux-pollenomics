"""One local realization per repeat is shared across analytical LOVE rings."""

from dataclasses import replace
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import LoveConfig, ValidationError, run_love
from bijux_pollenomics_lra.models.configuration import SHARED_LOCAL_DRAW_PROFILE
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.reconstruction import analytical
from bijux_pollenomics_lra.reconstruction.draws import multidraw
from bijux_pollenomics_lra.resources.examples import load_love_example


def _inputs() -> tuple[
    pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, LoveConfig
]:
    local, regional, params, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        3,
        repeats=2,
        stochastic=True,
        ppe_error=True,
        seed=42,
        retain_samples=True,
        analytical_cover_policy="source-raw",
        local_draw_profile=SHARED_LOCAL_DRAW_PROFILE,
    )
    return local, regional, params["ppes"], rings.iloc[8:11].copy(), config


def test_generated_local_draws_and_radius_contrasts_survive_ring_count_change() -> None:
    local, regional, params, rings, config = _inputs()
    regional_draws = np.full((2, 10), 0.1)
    full = run_love(
        local, regional, params, rings, config, regional_cover_draws=regional_draws
    )
    shorter = run_love(
        local,
        regional,
        params,
        rings,
        replace(config, max_ring=2),
        regional_cover_draws=regional_draws,
    )
    for name in ("local_ppe", "local_counts"):
        np.testing.assert_array_equal(full.samples[name], shorter.samples[name])
        assert full.samples[name].shape == (2, 10)
    np.testing.assert_array_equal(
        full.samples["raw_cover"][:, :2], shorter.samples["raw_cover"]
    )
    assert full.manifest.parameters["local_draw_profile"] == SHARED_LOCAL_DRAW_PROFILE
    assert full.manifest.inputs["effective_local_ppe"] == sha256_object(
        full.samples["local_ppe"]
    )
    assert full.manifest.inputs["effective_local_counts"] == sha256_object(
        full.samples["local_counts"]
    )
    for name in ("effective_local_ppe", "effective_local_counts"):
        assert full.manifest.inputs[name] == shorter.manifest.inputs[name]
    for repeat in range(2):
        weights = (
            full.samples["local_counts"][repeat] / full.samples["local_ppe"][repeat]
        )
        composition = weights / weights.sum()
        for ring in range(3):
            kreg = full.auxiliary["Kreg"].iloc[ring].to_numpy()
            kloc = full.auxiliary["Kloc"].iloc[ring].to_numpy()
            correction = (
                regional_draws[repeat] * kreg / np.sum(regional_draws[repeat] * kloc)
            )
            expected = composition * (1 + correction.sum()) - correction
            np.testing.assert_allclose(
                full.samples["raw_cover"][repeat, ring],
                expected,
                rtol=1e-12,
                atol=1e-12,
            )


def test_supplied_shared_inputs_are_reused_and_ring_specific_tensors_refuse() -> None:
    local, regional, params, rings, config = _inputs()
    taxa = len(local.columns) - 1
    local_ppe = np.tile(params["ppe"].to_numpy(), (2, 1))
    local_counts = np.tile(local.iloc[0, 1:].to_numpy(dtype=float), (2, 1))
    regional_draws = np.full((2, taxa), 1 / taxa)
    result = run_love(
        local,
        regional,
        params,
        rings,
        config,
        regional_cover_draws=regional_draws,
        local_ppe_draws=local_ppe,
        local_count_draws=local_counts,
    )
    np.testing.assert_array_equal(result.samples["local_ppe"], local_ppe)
    np.testing.assert_array_equal(result.samples["local_counts"], local_counts)
    for field, tensor in (
        ("local_ppe_draws", local_ppe),
        ("local_count_draws", local_counts),
    ):
        supplied: dict[str, Any] = {field: np.repeat(tensor[:, None, :], 3, axis=1)}
        with pytest.raises(ValidationError, match="must have shape"):
            run_love(
                local,
                regional,
                params,
                rings,
                config,
                regional_cover_draws=regional_draws,
                **supplied,
            )


def test_supplied_shared_counts_refuse_integer_precision_loss() -> None:
    local, regional, params, rings, config = _inputs()
    counts = np.tile(local.iloc[0, 1:].to_numpy(dtype=object), (2, 1))
    counts[0, 0] = 2**53 + 1
    with pytest.raises(ValidationError, match="exact"):
        run_love(
            local,
            regional,
            params,
            rings,
            config,
            regional_cover_draws=np.full((2, 10), 0.1),
            local_count_draws=counts,
        )


def test_default_source_profile_keeps_per_ring_sampling(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings, config = _inputs()
    seen = []

    def observe(counts: object, *, rng: Any = None) -> np.ndarray:
        values = multidraw(counts, rng=rng)
        seen.append(values.copy())
        return values

    monkeypatch.setattr(analytical, "multidraw", observe)
    default = replace(config, local_draw_profile="source-per-ring-v1")
    result = run_love(
        local,
        regional,
        params,
        rings,
        default,
        regional_cover_draws=np.full((2, 10), 0.1),
    )
    assert len(seen) == 6 and not np.array_equal(seen[0], seen[1])
    assert "local_draw_profile" not in result.manifest.parameters
    assert "local_counts" not in result.samples


def test_explicit_per_ring_scenarios_remain_supported_in_source_profile() -> None:
    local, regional, params, rings, config = _inputs()
    taxa = len(local.columns) - 1
    base = local.iloc[0, 1:].to_numpy(dtype=float)
    counts = np.tile(base, (2, 3, 1))
    counts[:, 1, 0] += 10
    ppe = np.tile(params["ppe"].to_numpy(), (2, 3, 1))
    ppe[:, 2, 0] *= 1.2
    result = run_love(
        local,
        regional,
        params,
        rings,
        replace(config, local_draw_profile="source-per-ring-v1"),
        regional_cover_draws=np.full((2, taxa), 1 / taxa),
        local_count_draws=counts,
        local_ppe_draws=ppe,
    )
    assert result.manifest.parameters["paired_local_ppe_draws"] is True
    assert result.manifest.parameters["paired_local_count_draws"] is True
    assert result.manifest.inputs["local_ppe_draws"] == sha256_object(ppe)
    assert result.manifest.inputs["local_count_draws"] == sha256_object(counts)
