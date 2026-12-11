"""Caller-supplied PPE realizations bind the paired regional and local stages."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import (
    LoveConfig,
    LRAConfig,
    RevealsConfig,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.results import LRAResult
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import paired
from bijux_pollenomics_lra.workflows.paired import run_lra
from bijux_pollenomics_lra.workflows.regional import run_reveals


def _case() -> tuple[
    pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, LRAConfig, pd.DataFrame
]:
    local, regional, data, rings = load_love_example()
    config = LRAConfig(
        RevealsConfig("lake", 300, iterations=2, stochastic=False, retain_samples=True),
        LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            2,
            repeats=2,
            stochastic=False,
            retain_samples=True,
            analytical_cover_policy="source-raw",
            local_draw_profile="shared-local-repeat-v1",
        ),
        seed=42,
    )
    values = np.tile(data["ppes"]["ppe"].to_numpy(), (2, 1))
    values[1, 0] *= 1.5
    draws = pd.DataFrame(values, columns=local.columns[1:])
    return local, regional.iloc[:1], data["ppes"], rings.iloc[8:10], config, draws


@pytest.mark.parametrize("precision", ["disqover-rounded-v1", "unrounded-v1"])
def test_joint_draws_match_independent_regional_and_local_equations(
    tmp_path: Path,
    precision: str,
) -> None:
    local, regional, params, rings, config, draws = _case()
    config = replace(config, reveals=replace(config.reveals, draw_precision=precision))
    result = run_lra(local, regional, params, rings, config, joint_ppe_draws=draws)
    assert result.regional.samples is not None
    np.testing.assert_array_equal(result.local.samples["local_ppe"], draws.to_numpy())
    assert result.manifest.parameters["joint_ppe_profile"] == "caller-shared-repeat-v1"
    assert (
        result.manifest.inputs["joint_ppe_draws"]
        == result.local.manifest.inputs["local_ppe_draws"]
    )
    for i, alpha in enumerate(draws.to_numpy()):
        regional_weights = (
            regional.iloc[0, 1:].to_numpy(dtype=float)
            / alpha
            / result.regional.deposition.to_numpy()
        )
        regional_percent = 100 * regional_weights / regional_weights.sum()
        if precision == "disqover-rounded-v1":
            regional_percent = np.round(regional_percent, 3)
        regional_cover = regional_percent / 100
        np.testing.assert_allclose(result.regional.samples[0, i], regional_cover * 100)
        local_weights = local.iloc[0, 1:].to_numpy(dtype=float) / alpha
        composition = local_weights / local_weights.sum()
        for j in range(2):
            kreg = result.local.auxiliary["Kreg"].iloc[j].to_numpy()
            kloc = result.local.auxiliary["Kloc"].iloc[j].to_numpy()
            correction = regional_cover * kreg / np.sum(regional_cover * kloc)
            expected = composition * (1 + correction.sum()) - correction
            np.testing.assert_allclose(
                result.local.samples["raw_cover"][i, j], expected
            )
    result.write(tmp_path / "paired")


def test_joint_draws_refuse_mismatched_taxa_shape_and_profiles() -> None:
    local, regional, params, rings, config, draws = _case()

    def run(candidate: pd.DataFrame, selected: LRAConfig = config) -> LRAResult:
        return run_lra(
            local, regional, params, rings, selected, joint_ppe_draws=candidate
        )

    with pytest.raises(ValidationError, match="taxa"):
        run(draws.iloc[:, ::-1])
    with pytest.raises(ValidationError, match="shape"):
        run(draws.iloc[:1])
    with pytest.raises(ValidationError, match="finite and positive"):
        run(draws * 0)
    with pytest.raises(ValidationError, match="shared local"):
        run(
            draws,
            replace(
                config,
                love=replace(config.love, local_draw_profile="source-per-ring-v1"),
            ),
        )
    with pytest.raises(ValidationError, match="coupled analytical"):
        run(draws, replace(config, couple_regional_draws=False))


def test_joint_taxa_do_not_equate_boolean_and_integer_labels() -> None:
    local, regional, params, rings, config, draws = _case()
    local.columns = [local.columns[0], 1, *local.columns[2:]]
    regional.columns = [regional.columns[0], 1, *regional.columns[2:]]
    draws.columns = [True, *draws.columns[1:]]
    with pytest.raises(ValidationError, match="taxon labels"):
        run_lra(local, regional, params, rings, config, joint_ppe_draws=draws)


def test_joint_taxa_refuse_normalized_duplicates() -> None:
    local, regional, params, rings, config, draws = _case()
    draws.columns = [1, "1", *draws.columns[2:]]
    with pytest.raises(ValidationError, match="taxon labels"):
        run_lra(local, regional, params, rings, config, joint_ppe_draws=draws)


def test_joint_ppe_refuses_detectably_inexact_integer_source() -> None:
    local, regional, params, rings, config, draws = _case()
    source = draws.astype(object)
    source.iloc[0, 0] = 2**53 + 1
    with pytest.raises(ValidationError, match="exact"):
        run_lra(local, regional, params, rings, config, joint_ppe_draws=source)


def test_joint_matrix_is_captured_before_either_stage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings, config, draws = _case()
    expected = draws.to_numpy(copy=True)
    original = run_reveals

    def mutate_after_regional(*args: Any, **kwargs: Any) -> Any:
        result = original(*args, **kwargs)
        draws.iloc[:, :] = 100
        return result

    monkeypatch.setattr(paired, "run_reveals", mutate_after_regional)
    result = run_lra(local, regional, params, rings, config, joint_ppe_draws=draws)
    np.testing.assert_array_equal(result.local.samples["local_ppe"], expected)
