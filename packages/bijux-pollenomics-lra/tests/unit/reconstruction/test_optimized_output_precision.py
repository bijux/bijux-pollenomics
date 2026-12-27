"""Unrounded optimized outputs retain the values consumed by the objective."""

from dataclasses import replace
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import LoveConfig, ValidationError, run_love


def _inputs() -> tuple[
    pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, LoveConfig
]:
    taxa = ["Alnus", "Betula", "Pinus"]
    local = pd.DataFrame([[1, 30, 50, 20]], columns=["coordinate", *taxa])
    regional = pd.DataFrame([[1, 60, 10, 30]], columns=["coordinate", *taxa])
    params = pd.DataFrame(
        {
            "Taxon": taxa,
            "fallspeed": [0.024, 0.035, 0.06],
            "ppe": [0.7, 2.2, 5.5],
            "ppe.error": [0.0, 0.0, 0.0],
        }
    )
    inner = np.array([10.0, 30.0, 100.0, 500.0])
    outer = np.array([30.0, 100.0, 500.0, 100000.0])
    area = np.pi * (outer**2 - inner**2)
    rings = pd.DataFrame(
        {
            "inner": inner,
            "outer": outer,
            "mean": (inner + outer) / 2,
            "ring": area,
            "terrestrial": area * [1.0, 0.7, 0.9, 0.6],
        }
    )
    config = LoveConfig(
        "optimized",
        "lake",
        300,
        12,
        1,
        repeats=1,
        stochastic=False,
        retain_samples=True,
        optimized_profile="ring-taxon-preserving",
    )
    return local, regional, params, rings, config


@pytest.mark.parametrize("candidate", [[1.0, 1.0, 1.0], [1e-7, 1.0, 1.0]])
def test_replay_unrounded_values_match_independent_forward_and_objective(
    candidate: list[float], tmp_path: Path
) -> None:
    local, regional, params, rings, config = _inputs()
    regional_fraction = np.array([0.89448, 0.04771, 0.05781])
    values = np.array(candidate)
    result = run_love(
        local,
        regional,
        params,
        rings,
        replace(config, optimized_output_policy="unrounded-v1"),
        regional_cover_draws=regional_fraction[None, :],
        replay_candidates=values[None, :],
    )
    cover = values / values.sum()
    np.testing.assert_array_equal(result.samples["cover"][0, 0], cover)
    assert result.samples["cover"][0, 0].sum() == pytest.approx(1, abs=1e-15)
    assert result.samples["cover"][0, 0, 0] > 0
    kernel = result.auxiliary["K"].to_numpy()
    fractions = result.auxiliary["terrestrial_fraction"].to_numpy()
    ppe = params["ppe"].to_numpy()
    local_part = (kernel[:1] * (cover * ppe)[None, :] * fractions[:1, None]).sum(axis=0)
    regional_part = (
        kernel[1:] * (regional_fraction * ppe)[None, :] * fractions[1:, None]
    ).sum(axis=0)
    prediction = local_part + regional_part
    prediction /= prediction.sum()
    np.testing.assert_allclose(
        result.samples["pollen_percentages"][0, 0] / 100, prediction, rtol=1e-14
    )
    observed = np.array([0.3, 0.5, 0.2]) + 0.001
    objective = np.sqrt(np.sum((np.log(prediction) - np.log(observed)) ** 2))
    assert result.objective_values is not None
    assert result.objective_values.iloc[0, 0] == pytest.approx(objective, rel=1e-14)
    assert result.manifest.parameters["optimized_output_policy"] == "unrounded-v1"
    destination = result.write(tmp_path / "product")
    contract = json.loads((destination / "result_contract.json").read_text())
    assert contract["optimized_output_policy"] == "unrounded-v1"
    saved = pd.read_csv(destination / "cover_mean.csv", index_col=0)
    np.testing.assert_allclose(saved.iloc[0], cover, rtol=1e-14)


def test_source_default_preserves_historical_rounding() -> None:
    local, regional, params, rings, config = _inputs()
    result = run_love(
        local,
        regional,
        params,
        rings,
        config,
        regional_cover_draws=np.array([[0.89448, 0.04771, 0.05781]]),
        replay_candidates=np.ones((1, 3)),
    )
    np.testing.assert_array_equal(
        result.samples["cover"][0, 0], [0.3333, 0.3333, 0.3333]
    )
    np.testing.assert_array_equal(
        result.samples["pollen_percentages"][0, 0], [43.71, 14.58, 41.71]
    )
    assert (
        result.manifest.parameters["optimized_output_policy"] == "source-compatible-v1"
    )
    assert (
        result.manifest.parameters["effective_options_contract"]
        == "love-effective-options.v1"
    )


def test_simplex_backend_keeps_unrounded_pollen_predictions() -> None:
    local, regional, params, rings, config = _inputs()
    config = replace(
        config,
        optimizer_backend="scipy.slsqp-simplex-uniform",
        optimizer_iterations=300,
        optimizer_max_evaluations=16000,
        optimizer_tolerance=1e-8,
    )
    draws = np.array([[0.89448, 0.04771, 0.05781]])
    old = run_love(local, regional, params, rings, config, regional_cover_draws=draws)
    new = run_love(
        local,
        regional,
        params,
        rings,
        replace(config, optimized_output_policy="unrounded-v1"),
        regional_cover_draws=draws,
    )
    np.testing.assert_array_equal(old.samples["cover"], new.samples["cover"])
    assert old.diagnostics[0].algorithm == "scipy.slsqp-simplex-uniform"
    assert old.objective_values is not None and new.objective_values is not None
    np.testing.assert_array_equal(old.objective_values, new.objective_values)
    np.testing.assert_allclose(
        old.samples["pollen_percentages"],
        np.round(new.samples["pollen_percentages"], 2),
        atol=1e-12,
    )
    assert not np.array_equal(
        old.samples["pollen_percentages"], new.samples["pollen_percentages"]
    )


def test_unsupported_policy_and_analytical_selection_refuse() -> None:
    _, _, _, _, config = _inputs()
    with pytest.raises(ValidationError, match="Unknown optimized"):
        replace(config, optimized_output_policy="unknown")
    with pytest.raises(ValidationError, match="requires optimized"):
        replace(
            config,
            method="analytical",
            optimized_profile="disqover-source",
            optimized_output_policy="unrounded-v1",
        )


def test_differential_evolution_policy_preserves_search_and_retains_terminal_values() -> (
    None
):
    local, regional, params, rings, config = _inputs()
    config = replace(
        config, seed=42, optimizer_iterations=300, optimizer_tolerance=0.01
    )
    draws = np.array([[0.89448, 0.04771, 0.05781]])
    source = run_love(
        local, regional, params, rings, config, regional_cover_draws=draws
    )
    precise = run_love(
        local,
        regional,
        params,
        rings,
        replace(config, optimized_output_policy="unrounded-v1"),
        regional_cover_draws=draws,
    )
    assert precise.diagnostics[0].algorithm == "scipy.differential_evolution"
    np.testing.assert_array_equal(source.diagnostics[0].x, precise.diagnostics[0].x)
    assert source.objective_values is not None and precise.objective_values is not None
    np.testing.assert_array_equal(source.objective_values, precise.objective_values)
    expected = precise.diagnostics[0].x / precise.diagnostics[0].x.sum()
    np.testing.assert_array_equal(precise.samples["cover"][0, 0], expected)
    assert not np.array_equal(source.samples["cover"], precise.samples["cover"])


def test_small_positive_predicted_pollen_survives_unrounded_policy() -> None:
    local, regional, params, rings, config = _inputs()
    draws = np.array([[1e-9, 0.5, 0.5 - 1e-9]])
    candidates = np.array([[1e-9, 1.0, 1.0]])
    source = run_love(
        local,
        regional,
        params,
        rings,
        config,
        regional_cover_draws=draws,
        replay_candidates=candidates,
    )
    precise = run_love(
        local,
        regional,
        params,
        rings,
        replace(config, optimized_output_policy="unrounded-v1"),
        regional_cover_draws=draws,
        replay_candidates=candidates,
    )
    assert source.samples["pollen_percentages"][0, 0, 0] == 0
    assert 0 < precise.samples["pollen_percentages"][0, 0, 0] < 0.005
