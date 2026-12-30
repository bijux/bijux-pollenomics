"""Declared percentage pollen uses explicit units and snapshot custody."""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    LoveConfig,
    RevealsConfig,
    ValidationError,
    run_love,
    run_reveals,
)
from bijux_pollenomics_lra.models.supplied_pollen import validate_percentage_pollen
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import regional as regional_workflow

PROFILE = "percentage-composition-v1"


def _inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    local, regional, params, rings = load_love_example()
    local = local.iloc[:, :4].copy()
    regional = regional.iloc[:, :4].copy()
    local.iloc[0, 1:] = [5, 3, 0]
    regional.iloc[0, 1:] = [5, 3, 0]
    return local, regional, params["ppes"].iloc[:3].copy(), rings


def test_reveals_counterfactual_percentages_are_consumed_and_recorded(
    tmp_path: Path,
) -> None:
    _, pollen, params, _ = _inputs()
    config = RevealsConfig(
        "lake", 300, iterations=2, stochastic=False, retain_samples=True
    )
    draws = np.array([[[20.0, 30.0, 50.0], [40.0, 30.0, 30.0]]])
    strict = run_reveals(
        pollen,
        params,
        config,
        pollen_draws=draws,
        input_ownership="snapshot",
        supplied_pollen_contract=PROFILE,
    )
    legacy = run_reveals(
        pollen, params, config, pollen_draws=draws, input_ownership="snapshot"
    )
    assert strict.manifest.parameters["supplied_pollen_contract"] == PROFILE
    assert strict.samples is not None and legacy.samples is not None
    np.testing.assert_array_equal(strict.samples, legacy.samples)
    assert not np.array_equal(strict.samples[0, 0], strict.samples[0, 1])
    assert (
        strict.samples[0, 0, 2] > 0
    )  # Counterfactual permits a previously absent taxon.
    saved = json.loads(
        (strict.write(tmp_path / "regional") / "run_manifest.json").read_text()
    )
    assert saved["parameters"]["supplied_pollen_contract"] == PROFILE


@pytest.mark.parametrize("shared", [False, True])
def test_analytical_love_uses_percentage_vectors_without_admission_normalization(
    shared: bool,
) -> None:
    local, regional, params, rings = _inputs()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=2,
        stochastic=False,
        retain_samples=True,
        local_draw_profile="shared-local-repeat-v1" if shared else "source-per-ring-v1",
    )
    row = np.array([20.0, 30.0, 50.0])
    draws = np.tile(row, (2, 1)) if shared else np.tile(row, (2, 10, 1))
    strict = run_love(
        local,
        regional,
        params,
        rings,
        config,
        local_count_draws=draws,
        input_ownership="snapshot",
        supplied_pollen_contract=PROFILE,
    )
    legacy = run_love(
        local,
        regional,
        params,
        rings,
        config,
        local_count_draws=draws,
        input_ownership="snapshot",
    )
    assert strict.manifest.parameters["supplied_pollen_contract"] == PROFILE
    pd.testing.assert_frame_equal(strict.cover["mean"], legacy.cover["mean"])


def test_optimized_love_accepts_counterfactual_percentage_draws() -> None:
    local, regional, params, _ = _inputs()
    inner, outer = np.array([10.0, 30.0, 100.0]), np.array([30.0, 100.0, 500.0])
    area = np.pi * (outer**2 - inner**2)
    rings = pd.DataFrame(
        {
            "inner": inner,
            "outer": outer,
            "mean": (inner + outer) / 2,
            "ring": area,
            "terrestrial": area,
        }
    )
    config = LoveConfig(
        "optimized",
        "lake",
        300,
        12.9,
        1,
        repeats=1,
        stochastic=False,
        optimized_profile="ring-taxon-preserving",
        optimized_output_policy="unrounded-v1",
    )
    draws = np.array([[20.0, 30.0, 50.0]])
    result = run_love(
        local,
        regional,
        params,
        rings,
        config,
        local_count_draws=draws,
        replay_candidates=np.array([[0.2, 0.4, 0.4]]),
        input_ownership="snapshot",
        supplied_pollen_contract=PROFILE,
    )
    assert result.manifest.parameters["supplied_pollen_contract"] == PROFILE
    assert result.manifest.parameters["supplied_pollen_sampling_law"] == "unverified"
    assert result.pollen_percentages is not None and result.objective_values is not None
    predicted = result.pollen_percentages["mean"].iloc[0].to_numpy() / 100
    expected = np.sqrt(
        np.sum((np.log(predicted) - np.log(draws[0] / 100 + 0.001)) ** 2)
    )
    assert result.objective_values.iloc[0, 0] == pytest.approx(expected, rel=1e-12)


def test_snapshot_keeps_consumed_percentage_draws_and_manifest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, pollen, params, _ = _inputs()
    config = RevealsConfig(
        "lake", 300, iterations=1, stochastic=False, retain_samples=True
    )
    draws = np.array([[[20.0, 30.0, 50.0]]])
    original_hash = sha256_object(draws)
    expected = run_reveals(
        pollen,
        params,
        config,
        pollen_draws=draws.copy(),
        input_ownership="snapshot",
        supplied_pollen_contract=PROFILE,
    )
    validator = validate_percentage_pollen

    def mutate_caller(captured: Any, shape: tuple[int, ...]) -> None:
        draws[0, 0] = [100.0, 0.0, 0.0]
        validator(captured, shape)

    monkeypatch.setattr(regional_workflow, "validate_percentage_pollen", mutate_caller)
    actual = run_reveals(
        pollen,
        params,
        config,
        pollen_draws=draws,
        input_ownership="snapshot",
        supplied_pollen_contract=PROFILE,
    )
    assert actual.samples is not None and expected.samples is not None
    np.testing.assert_array_equal(actual.samples, expected.samples)
    assert actual.manifest.inputs["pollen_draws"] == original_hash
    assert actual.manifest.inputs["pollen_draws"] != sha256_object(draws)


@pytest.mark.parametrize(
    "values",
    [
        [0.2, 0.3, 0.5],
        [20, 30, 49],
        [0, 0, 0],
        [-1, 1, 100],
        [101, 0, 0],
        [float("nan"), 0, 100],
        [True, 0, 99],
    ],
)
def test_refuses_nonpercentage_or_invalid_values(values: list[object]) -> None:
    with pytest.raises(ValidationError):
        validate_percentage_pollen([[values]], (1, 1, 3))


def test_closure_tolerance_and_shape_are_explicit() -> None:
    validate_percentage_pollen([[[50.0, 50.0 + 5e-11]]], (1, 1, 2))
    with pytest.raises(ValidationError, match="sum to 100"):
        validate_percentage_pollen([[[50.0, 50.0 + 2e-10]]], (1, 1, 2))
    with pytest.raises(ValidationError, match="axes"):
        validate_percentage_pollen([[[50.0, 50.0]]], (1, 2, 2))


def test_percentage_declaration_requires_snapshot_and_explicit_draws() -> None:
    _, pollen, params, _ = _inputs()
    config = RevealsConfig("lake", 300, iterations=1, stochastic=False)
    with pytest.raises(ValidationError, match="snapshot ownership"):
        run_reveals(
            pollen,
            params,
            config,
            pollen_draws=[[[20, 30, 50]]],
            supplied_pollen_contract=PROFILE,
        )
    with pytest.raises(ValidationError, match="explicit draws"):
        run_reveals(
            pollen,
            params,
            config,
            input_ownership="snapshot",
            supplied_pollen_contract=PROFILE,
        )
