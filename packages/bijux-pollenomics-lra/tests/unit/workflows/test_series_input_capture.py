"""A series can bind all paired children to one captured input set."""

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import (
    LoveConfig,
    LRAConfig,
    RevealsConfig,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import series


def inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    local, regional, data, rings = load_love_example()
    local = pd.concat([local, local], ignore_index=True)
    regional = pd.concat([regional, regional], ignore_index=True)
    local.iloc[:, 0] = [1.0, 2.0]
    regional.iloc[:, 0] = [1.0, 2.0]
    return local, regional, data["ppes"], rings


def config(method: str = "analytical") -> LRAConfig:
    opts = (
        {"analytical_cover_policy": "source-raw"}
        if method == "analytical"
        else {"optimized_profile": "ring-taxon-preserving"}
    )
    return LRAConfig(
        RevealsConfig("lake", 300, iterations=3, stochastic=False),
        LoveConfig(method, "lake", 300, 12.9, 10, repeats=3, stochastic=False, **opts),
        seed=42,
    )


def test_snapshot_keeps_all_children_bound_to_the_same_captured_inputs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings = inputs()
    originals = {
        "local_pollen": sha256_object(local),
        "regional_pollen": sha256_object(regional),
        "params": sha256_object(params),
        "rings": sha256_object(rings),
    }
    expected = series.run_lra_series(
        local, regional, params, rings, config(), input_ownership="snapshot"
    )
    initial_children = {
        key: (sha256_object(local.iloc[[i]]), sha256_object(regional.iloc[[i]]))
        for i, key in enumerate(expected.runs)
    }
    original = series.run_lra
    calls = 0

    def mutate_after_first(*args: object, **kwargs: object) -> object:
        nonlocal calls
        result = original(*args, **kwargs)
        calls += 1
        if calls == 1:
            local.iloc[1, 1] += 10
            regional.iloc[1, 1] += 100
            params.loc[params.index[0], "ppe"] *= 2
            rings.loc[rings.index[0], "outer"] += 0.01
        return result

    monkeypatch.setattr(series, "run_lra", mutate_after_first)
    actual = series.run_lra_series(
        local, regional, params, rings, config(), input_ownership="snapshot"
    )
    assert actual.manifest.inputs == originals
    assert actual.manifest.parameters["input_ownership"] == "snapshot"
    for key, child in actual.runs.items():
        assert child.manifest.inputs["local_pollen"] == initial_children[key][0]
        assert child.manifest.inputs["regional_pollen"] == initial_children[key][1]
        assert child.manifest.inputs["params"] == originals["params"]
        assert child.manifest.inputs["rings"] == originals["rings"]
        assert child.manifest.parameters["input_ownership"] == "snapshot"
        assert actual.manifest.parameters["run_manifest_sha256"][key] == sha256_object(
            child.manifest.scientific_identity()
        )
        pd.testing.assert_frame_equal(
            child.local.cover["mean"], expected.runs[key].local.cover["mean"]
        )


def test_snapshot_keeps_optimizer_candidates_and_series_manifest_aligned(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings = inputs()
    land = rings["terrestrial"] > 0
    rings["ring"] = np.pi * (rings["outer"] ** 2 - rings["inner"] ** 2)
    rings["terrestrial"] = rings["ring"] * land
    candidates = np.full((1, len(local.columns) - 1), 0.1)
    digest = sha256_object(candidates)
    original = series.run_lra
    calls = 0

    def mutate_after_first(*args: object, **kwargs: object) -> object:
        nonlocal calls
        result = original(*args, **kwargs)
        calls += 1
        if calls == 1:
            candidates[0, 0] = 0.9
        return result

    monkeypatch.setattr(series, "run_lra", mutate_after_first)
    actual = series.run_lra_series(
        local,
        regional,
        params,
        rings,
        config("optimized"),
        replay_candidates=candidates,
        input_ownership="snapshot",
    )
    assert actual.manifest.inputs["replay_candidates"] == digest
    for key, child in actual.runs.items():
        assert child.manifest.inputs["replay_candidates"] == digest
        assert child.local.manifest.inputs["replay_candidates"] == digest
        assert actual.manifest.parameters["run_manifest_sha256"][key] == sha256_object(
            child.manifest.scientific_identity()
        )


def test_borrowed_series_default_remains_unmarked() -> None:
    local, regional, params, rings = inputs()
    result = series.run_lra_series(local, regional, params, rings, config())
    assert "input_ownership" not in result.manifest.parameters
    assert all(
        "input_ownership" not in item.manifest.parameters
        for item in result.runs.values()
    )


@pytest.mark.parametrize("ownership", ["invalid", None, True])
def test_bad_ownership_fails_before_series_execution(ownership: object) -> None:
    local, regional, params, rings = inputs()
    with pytest.raises(ValidationError, match="ownership"):
        series.run_lra_series(
            local, regional, params, rings, config(), input_ownership=ownership
        )


def test_snapshot_refuses_metadata_before_any_child(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings = inputs()
    params.attrs["unit"] = {"name": "count"}
    monkeypatch.setattr(series, "run_lra", lambda *_a, **_kw: pytest.fail("executed"))
    with pytest.raises(ValidationError, match="snapshot.*metadata"):
        series.run_lra_series(
            local, regional, params, rings, config(), input_ownership="snapshot"
        )
