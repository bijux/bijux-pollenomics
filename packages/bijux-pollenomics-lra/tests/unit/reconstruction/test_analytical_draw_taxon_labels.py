"""Named nested tensors must not lose taxon identity before LOVE admission."""

from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import LoveConfig, ValidationError, run_love
from bijux_pollenomics_lra.reconstruction.analytical import LOVEr
from bijux_pollenomics_lra.resources.examples import load_love_example


def _example():
    local, regional, parameters, rings = load_love_example()
    taxa = list(local.columns[1:])
    ppe = np.tile(parameters["ppes"]["ppe"].to_numpy(), (2, 2, 1))
    counts = np.tile(local.iloc[0, 1:].to_numpy(dtype=float), (2, 2, 1))
    return local, regional, parameters, rings.iloc[8:10].copy(), taxa, ppe, counts


@pytest.mark.parametrize("field", ["local_ppe_draws", "local_count_draws"])
@pytest.mark.parametrize("reverse", [False, True])
def test_low_level_rejects_nested_named_frames_before_coercion(
    field: str, reverse: bool
) -> None:
    local, regional, parameters, rings, taxa, ppe, counts = _example()
    data = ppe if field == "local_ppe_draws" else counts
    frames = [pd.DataFrame(draw, columns=taxa) for draw in data]
    if reverse:
        frames = [frame.iloc[:, ::-1] for frame in frames]
    supplied: dict[str, Any] = {"local_ppe_draws": ppe, "local_count_draws": counts}
    supplied[field] = frames
    with pytest.raises(ValidationError, match=f"{field}.*labels"):
        LOVEr(
            local,
            regional,
            parameters,
            rings,
            2,
            repeats=2,
            stochastic=False,
            regional_cover_draws=np.full((2, 10), 0.1),
            **supplied,
        )


@pytest.mark.parametrize("field", ["local_ppe_draws", "local_count_draws"])
@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
def test_public_workflow_rejects_nested_frames_before_capture(
    field: str, ownership: str
) -> None:
    local, regional, parameters, rings, taxa, ppe, counts = _example()
    data = ppe if field == "local_ppe_draws" else counts
    supplied: dict[str, Any] = {"local_ppe_draws": ppe, "local_count_draws": counts}
    supplied[field] = [pd.DataFrame(draw, columns=taxa) for draw in data]
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        2,
        repeats=2,
        stochastic=False,
        analytical_cover_policy="source-raw",
    )
    with pytest.raises(ValidationError, match=f"{field}.*labels"):
        run_love(
            local,
            regional,
            parameters["ppes"],
            rings,
            config,
            input_ownership=ownership,
            regional_cover_draws=np.full((2, 10), 0.1),
            **supplied,
        )


def test_unlabelled_positional_tensors_remain_valid() -> None:
    local, regional, parameters, rings, _, ppe, counts = _example()
    direct = LOVEr(
        local,
        regional,
        parameters,
        rings,
        2,
        repeats=2,
        stochastic=False,
        regional_cover_draws=np.full((2, 10), 0.1),
        local_ppe_draws=ppe,
        local_count_draws=counts,
    )
    assert np.isfinite(direct["Mean"].to_numpy()).all()


@pytest.mark.parametrize("field", ["local_ppe_draws", "local_count_draws"])
def test_object_array_hiding_labelled_series_is_refused(field: str) -> None:
    local, regional, parameters, rings, taxa, ppe, counts = _example()
    hidden = np.empty(1, dtype=object)
    hidden[0] = pd.Series(np.ones(len(taxa)), index=taxa)
    supplied: dict[str, Any] = {"local_ppe_draws": ppe, "local_count_draws": counts}
    supplied[field] = hidden
    with pytest.raises(ValidationError, match=f"{field}.*labels"):
        LOVEr(
            local,
            regional,
            parameters,
            rings,
            2,
            repeats=2,
            stochastic=False,
            regional_cover_draws=np.full((2, 10), 0.1),
            **supplied,
        )
