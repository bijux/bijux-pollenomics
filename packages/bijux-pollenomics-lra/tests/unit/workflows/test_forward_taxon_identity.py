"""Taxon labels are checked before forward and replay conversion."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    ForwardConfig,
    LoveConfig,
    ValidationError,
    prepare_forward_inputs,
    run_love,
)
from bijux_pollenomics_lra.optimization.solver import ReplayOptimizer
from bijux_pollenomics_lra.resources.examples import load_love_example

from .test_forward import _inputs


def test_forward_series_requires_complete_ordered_taxa() -> None:
    params, rings = _inputs()
    taxa = params["Taxon"].tolist()
    cover = pd.Series([0.0, 0.0, 1.0], index=taxa)
    expected = prepare_forward_inputs(
        params, rings, cover.to_numpy(), ForwardConfig(2, 20)
    )
    actual = prepare_forward_inputs(params, rings, cover, ForwardConfig(2, 20))
    np.testing.assert_array_equal(
        actual.regional_deposition, expected.regional_deposition
    )
    for invalid in (
        cover.iloc[::-1],
        cover.set_axis([taxa[0], taxa[0], taxa[2]]),
        cover.set_axis([taxa[0], taxa[1], "other"]),
    ):
        with pytest.raises(ValidationError, match="taxon labels"):
            prepare_forward_inputs(params, rings, invalid, ForwardConfig(2, 20))
    reversed_positional = prepare_forward_inputs(
        params, rings, cover.to_numpy()[::-1], ForwardConfig(2, 20)
    )
    assert not np.array_equal(
        reversed_positional.regional_deposition, expected.regional_deposition
    )


def optimized_inputs() -> tuple[Any, Any, Any, Any, LoveConfig]:
    local, regional, data, rings = load_love_example()
    land = rings["terrestrial"] > 0
    rings["ring"] = np.pi * (rings["outer"] ** 2 - rings["inner"] ** 2)
    rings["terrestrial"] = rings["ring"] * land
    config = LoveConfig(
        "optimized",
        "lake",
        300,
        12.9,
        10,
        repeats=2,
        stochastic=False,
        optimized_profile="ring-taxon-preserving",
    )
    return local, regional, data["ppes"], rings, config


def test_public_optimized_replay_validates_labels_and_keeps_positional() -> None:
    local, regional, params, rings, config = optimized_inputs()
    taxa = list(local.columns[1:])
    values = np.full((1, len(taxa)), 0.1)
    values[0, 0], values[0, -1] = 0.05, 0.15
    frame = pd.DataFrame(values, columns=taxa)
    expected = run_love(
        local, regional, params, rings, config, replay_candidates=values
    )
    actual = run_love(local, regional, params, rings, config, replay_candidates=frame)
    pd.testing.assert_frame_equal(actual.cover["mean"], expected.cover["mean"])
    with pytest.raises(ValidationError, match="taxon labels"):
        run_love(
            local,
            regional,
            params,
            rings,
            config,
            replay_candidates=frame.iloc[:, ::-1],
        )
    with pytest.raises(ValidationError, match="snapshot"):
        run_love(
            local,
            regional,
            params,
            rings,
            config,
            replay_candidates=frame,
            input_ownership="snapshot",
        )
    snapshot = run_love(
        local,
        regional,
        params,
        rings,
        config,
        replay_candidates=values,
        input_ownership="snapshot",
    )
    pd.testing.assert_frame_equal(snapshot.cover["mean"], expected.cover["mean"])


def test_low_level_replay_cannot_guess_labeled_taxa() -> None:
    with pytest.raises(ValidationError, match="taxon labels"):
        ReplayOptimizer(pd.DataFrame([[0.2, 0.8]], columns=["A", "B"]))
    with pytest.raises(ValidationError, match="taxon labels"):
        ReplayOptimizer([pd.Series([0.2, 0.8], index=["A", "B"])])
    np.testing.assert_array_equal(
        ReplayOptimizer([[0.2, 0.8]]).candidates, [[0.2, 0.8]]
    )


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
def test_public_love_refuses_nested_regional_draw_labels(ownership: str) -> None:
    local, regional, params, rings, config = optimized_inputs()
    taxa = list(local.columns[1:])
    vector = pd.Series(np.full(len(taxa), 1 / len(taxa)), index=taxa).iloc[::-1]
    with pytest.raises(ValidationError, match="taxon labels|snapshot"):
        run_love(
            local,
            regional,
            params,
            rings,
            config,
            regional_cover_draws=[vector, vector],
            input_ownership=ownership,
        )


def test_public_love_regional_draws_preserve_labeled_and_positional_controls() -> None:
    local, regional, params, rings, config = optimized_inputs()
    taxa = list(local.columns[1:])
    values = np.full((2, len(taxa)), 1 / len(taxa))
    frame = pd.DataFrame(values, columns=taxa)
    candidates = np.full((1, len(taxa)), 0.1)
    positional = run_love(
        local,
        regional,
        params,
        rings,
        config,
        replay_candidates=candidates,
        regional_cover_draws=values,
    )
    labeled = run_love(
        local,
        regional,
        params,
        rings,
        config,
        replay_candidates=candidates,
        regional_cover_draws=frame,
    )
    pd.testing.assert_frame_equal(labeled.cover["mean"], positional.cover["mean"])
    with pytest.raises(ValidationError, match="taxon labels"):
        run_love(
            local,
            regional,
            params,
            rings,
            config,
            replay_candidates=candidates,
            regional_cover_draws=frame.iloc[:, ::-1],
        )
    snapshot = run_love(
        local,
        regional,
        params,
        rings,
        config,
        replay_candidates=candidates,
        regional_cover_draws=values,
        input_ownership="snapshot",
    )
    pd.testing.assert_frame_equal(snapshot.cover["mean"], positional.cover["mean"])


@pytest.mark.parametrize("problem", ["duplicate", "missing"])
def test_public_replay_rejects_duplicate_and_unknown_taxon_labels(problem: str) -> None:
    local, regional, params, rings, config = optimized_inputs()
    taxa = list(local.columns[1:])
    labels = (
        [taxa[0], taxa[0], *taxa[2:]]
        if problem == "duplicate"
        else [*taxa[:-1], "other"]
    )
    frame = pd.DataFrame(np.full((1, len(taxa)), 0.1), columns=labels)
    with pytest.raises(ValidationError, match="taxon labels"):
        run_love(local, regional, params, rings, config, replay_candidates=frame)


def test_forward_refuses_labels_nested_inside_a_labeled_series() -> None:
    params, rings = _inputs()
    taxa = params["Taxon"].tolist()
    cover = pd.Series(
        [pd.Series([0.0], index=["other"]), 0.0, 1.0], index=taxa, dtype=object
    )
    with pytest.raises(ValidationError, match="taxon labels"):
        prepare_forward_inputs(params, rings, cover, ForwardConfig(2, 20))
