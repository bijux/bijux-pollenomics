"""Paired reconstruction can capture one shared set of caller inputs."""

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
from bijux_pollenomics_lra.workflows import paired


def config() -> LRAConfig:
    return LRAConfig(
        RevealsConfig("lake", 300, iterations=3, stochastic=False),
        LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            10,
            repeats=3,
            stochastic=False,
            analytical_cover_policy="source-raw",
        ),
        seed=42,
    )


def test_snapshot_keeps_parent_and_children_on_the_same_inputs_after_mutation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, data, rings = load_love_example()
    params = data["ppes"]
    assert config().couple_regional_draws is True
    original_hashes = {
        "local_pollen": sha256_object(local),
        "regional_pollen": sha256_object(regional),
        "params": sha256_object(params),
        "rings": sha256_object(rings),
    }
    expected = paired.run_lra(
        local, regional, params, rings, config(), input_ownership="snapshot"
    )
    original = paired.run_reveals

    def mutate_after_regional(*args: object, **kwargs: object) -> object:
        result = original(*args, **kwargs)
        local.iloc[0, 1] += 10
        regional.iloc[0, 1] += 100
        params.loc[params.index[0], "ppe"] *= 2
        rings.loc[rings.index[0], "outer"] += 0.01
        return result

    monkeypatch.setattr(paired, "run_reveals", mutate_after_regional)
    result = paired.run_lra(
        local, regional, params, rings, config(), input_ownership="snapshot"
    )
    pd.testing.assert_frame_equal(result.regional.table, expected.regional.table)
    pd.testing.assert_frame_equal(
        result.local.cover["mean"], expected.local.cover["mean"]
    )
    assert result.manifest.inputs == original_hashes
    assert (
        result.regional.manifest.inputs["pollen"] == original_hashes["regional_pollen"]
    )
    assert result.regional.manifest.inputs["params"] == original_hashes["params"]
    for name in ("local_pollen", "regional_pollen", "params", "rings"):
        assert result.local.manifest.inputs[name] == original_hashes[name]
    assert result.manifest.parameters["input_ownership"] == "snapshot"
    assert result.regional.manifest.parameters["input_ownership"] == "parent-snapshot"
    assert result.local.manifest.parameters["input_ownership"] == "parent-snapshot"
    assert result.manifest.parameters["local_child_manifest_sha256"] == sha256_object(
        result.local.manifest.scientific_identity()
    )
    assert result.manifest.parameters[
        "regional_child_manifest_sha256"
    ] == sha256_object(result.regional.manifest.scientific_identity())


def test_borrowed_default_is_preserved() -> None:
    local, regional, data, rings = load_love_example()
    result = paired.run_lra(local, regional, data["ppes"], rings, config())
    assert "input_ownership" not in result.manifest.parameters


@pytest.mark.parametrize("ownership", ["invalid", True, None])
def test_unknown_ownership_refuses_before_numerical_work(ownership: object) -> None:
    local, regional, data, rings = load_love_example()
    with pytest.raises(ValidationError, match="ownership"):
        paired.run_lra(
            local, regional, data["ppes"], rings, config(), input_ownership=ownership
        )


def test_snapshot_rejects_unsupported_input_before_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, data, rings = load_love_example()
    regional.index = pd.Index([object()])
    monkeypatch.setattr(
        paired, "run_reveals", lambda *_a, **_kw: pytest.fail("executed")
    )
    with pytest.raises(ValidationError, match="snapshot"):
        paired.run_lra(
            local, regional, data["ppes"], rings, config(), input_ownership="snapshot"
        )


def test_snapshot_copies_replay_candidates() -> None:
    from bijux_pollenomics_lra.workflows.paired_input_capture import (
        capture_paired_inputs,
    )

    local, regional, data, rings = load_love_example()
    candidates = np.array([[0.2, 0.8]])
    captured = capture_paired_inputs(
        local, regional, data["ppes"], rings, config(), candidates
    )
    candidates[0, 0] = -1
    assert captured[-1][0, 0] == 0.2


def test_snapshot_rejects_nested_candidate_dtype_metadata() -> None:
    from bijux_pollenomics_lra.workflows.paired_input_capture import (
        capture_paired_inputs,
    )

    local, regional, data, rings = load_love_example()
    candidates = [np.array([0.5], dtype=np.dtype("f8", metadata={"unit": "fraction"}))]
    with pytest.raises(ValidationError, match="snapshot.*metadata"):
        capture_paired_inputs(
            local, regional, data["ppes"], rings, config(), candidates
        )


def test_snapshot_binds_optimized_replay_after_between_stage_mutation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, data, rings = load_love_example()
    land = rings["terrestrial"] > 0
    rings["ring"] = np.pi * (rings["outer"] ** 2 - rings["inner"] ** 2)
    rings["terrestrial"] = rings["ring"] * land
    candidates = np.full((1, len(local.columns) - 1), 0.1)
    digest = sha256_object(candidates)
    paired_config = LRAConfig(
        RevealsConfig("lake", 300, iterations=2, stochastic=False),
        LoveConfig(
            "optimized",
            "lake",
            300,
            12.9,
            10,
            repeats=2,
            stochastic=False,
            optimized_profile="ring-taxon-preserving",
        ),
        seed=42,
    )
    assert paired_config.couple_regional_draws is True
    expected = paired.run_lra(
        local,
        regional,
        data["ppes"],
        rings,
        paired_config,
        replay_candidates=candidates,
        input_ownership="snapshot",
    )
    original = paired.run_reveals

    def mutate_candidates(*args: object, **kwargs: object) -> object:
        result = original(*args, **kwargs)
        candidates[0, 0] = 0.9
        return result

    monkeypatch.setattr(paired, "run_reveals", mutate_candidates)
    actual = paired.run_lra(
        local,
        regional,
        data["ppes"],
        rings,
        paired_config,
        replay_candidates=candidates,
        input_ownership="snapshot",
    )
    pd.testing.assert_frame_equal(
        actual.local.cover["mean"], expected.local.cover["mean"]
    )
    assert actual.local.manifest.inputs["replay_candidates"] == digest
    assert actual.manifest.inputs["replay_candidates"] == digest
    assert actual.manifest.parameters["local_child_manifest_sha256"] == sha256_object(
        actual.local.manifest.scientific_identity()
    )


@pytest.mark.parametrize("metadata", ["attrs", "dtype"])
def test_snapshot_refuses_unowned_frame_metadata_before_execution(
    metadata: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    local, regional, data, rings = load_love_example()
    if metadata == "attrs":
        regional.attrs["unit"] = {"name": "counts"}
    else:
        values = regional.iloc[:, 1].to_numpy(
            dtype=np.dtype("f8", metadata={"unit": "count"})
        )
        regional[regional.columns[1]] = values
        if regional.dtypes.iloc[1].metadata is None:
            pytest.skip("pandas discarded dtype metadata during construction")
    monkeypatch.setattr(
        paired, "run_reveals", lambda *_a, **_kw: pytest.fail("executed")
    )
    with pytest.raises(ValidationError, match="snapshot.*metadata"):
        paired.run_lra(
            local, regional, data["ppes"], rings, config(), input_ownership="snapshot"
        )
