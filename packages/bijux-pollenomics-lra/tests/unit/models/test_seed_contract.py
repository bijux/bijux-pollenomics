"""Configuration seeds must execute without changing accepted entropy."""

import json
from pathlib import Path
from typing import Any, cast

import jsonschema
import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import (
    LoveConfig,
    LRAConfig,
    RegionalDrawLoveConfig,
    RevealsConfig,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.provenance.manifest import build_manifest
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.resources.schemas import load_schema
from bijux_pollenomics_lra.workflows.paired import run_lra
from bijux_pollenomics_lra.workflows.regional import run_reveals


def config(kind: str, seed: Any) -> Any:
    if kind == "reveals":
        return RevealsConfig("lake", 300, iterations=4, seed=seed)
    if kind == "love":
        return LoveConfig("analytical", "lake", 300, 12.9, 10, repeats=2, seed=seed)
    if kind == "regional_draws":
        return RegionalDrawLoveConfig(12.9, 10, repeats=2, seed=seed)
    return LRAConfig(
        RevealsConfig("lake", 300, iterations=4),
        LoveConfig("analytical", "lake", 300, 12.9, 10, repeats=2),
        seed=seed,
    )


@pytest.mark.parametrize("kind", ["reveals", "love", "regional_draws", "paired"])
@pytest.mark.parametrize("seed", [42.0, "42", "42.0", [42.0], np.array(42)])
def test_previously_failing_seed_is_normalized_to_exact_integer(
    kind: str, seed: Any
) -> None:
    result = config(kind, seed)
    assert type(result.seed) is int and result.seed == 42
    assert result.as_dict()["seed"] == 42


@pytest.mark.parametrize("kind", ["reveals", "love", "regional_draws", "paired"])
@pytest.mark.parametrize("seed", [[42], (42,), np.array([42]), ["42"]])
def test_working_singleton_sequence_preserves_seed_entropy(
    kind: str, seed: Any
) -> None:
    result = config(kind, seed)
    assert isinstance(result.seed, tuple)
    assert result.as_dict()["seed"] == list(seed)
    np.testing.assert_array_equal(
        np.random.SeedSequence(result.seed).generate_state(8),
        np.random.SeedSequence(seed).generate_state(8),
    )


@pytest.mark.parametrize("kind", ["reveals", "love", "regional_draws", "paired"])
@pytest.mark.parametrize("seed", [2**53 + 1, np.int64(2**53 + 1), "9007199254740993"])
def test_large_integer_entropy_stays_exact(kind: str, seed: Any) -> None:
    result = config(kind, seed)
    assert int(result.seed) == 2**53 + 1
    assert int(result.as_dict()["seed"]) == 2**53 + 1
    np.testing.assert_array_equal(
        np.random.SeedSequence(result.seed).generate_state(8),
        np.random.SeedSequence(2**53 + 1).generate_state(8),
    )


@pytest.mark.parametrize("kind", ["reveals", "love", "regional_draws", "paired"])
@pytest.mark.parametrize(
    "seed", [True, -1, 42.5, float("nan"), "42.00000000000000000001", [1, 2]]
)
def test_invalid_or_inexact_seed_refuses_early(kind: str, seed: Any) -> None:
    with pytest.raises(ValidationError, match="seed"):
        config(kind, seed)


def test_normalized_seed_executes_and_is_saved_as_used(tmp_path: Path) -> None:
    _, regional, inputs, _ = load_love_example()
    configuration = RevealsConfig(
        "lake",
        300,
        iterations=4,
        stochastic=True,
        retain_samples=True,
        seed=cast(Any, "9007199254740993"),
    )
    first = run_reveals(regional, inputs["ppes"], configuration)
    second = run_reveals(regional, inputs["ppes"], configuration)
    np.testing.assert_array_equal(first.samples, second.samples)
    path = first.manifest.write(tmp_path / "manifest.json")
    saved = json.loads(path.read_text())
    assert saved["seed"] == saved["parameters"]["seed"] == 2**53 + 1


def test_working_singleton_sequence_runs_with_unchanged_manifest(
    tmp_path: Path,
) -> None:
    local, regional, inputs, rings = load_love_example()
    configuration = config("paired", [42])
    first = run_lra(local, regional, inputs["ppes"], rings, configuration)
    second = run_lra(local, regional, inputs["ppes"], rings, configuration)
    assert first.manifest.as_dict()["seed"] == [42]
    assert first.manifest.as_dict()["parameters"]["seed"] == [42]
    assert first.regional.manifest.seed == second.regional.manifest.seed
    assert first.local.manifest.seed == second.local.manifest.seed
    np.testing.assert_array_equal(
        first.regional.table.to_numpy(), second.regional.table.to_numpy()
    )
    np.testing.assert_array_equal(
        first.local.cover["mean"].to_numpy(), second.local.cover["mean"].to_numpy()
    )


@pytest.mark.parametrize("seed", [42.0, "42", [42]])
def test_supported_seed_forms_match_integer_workflow_draws(seed: Any) -> None:
    _, regional, inputs, _ = load_love_example()
    reference = run_reveals(
        regional,
        inputs["ppes"],
        RevealsConfig(
            "lake", 300, iterations=4, stochastic=True, retain_samples=True, seed=42
        ),
    )
    actual = run_reveals(
        regional,
        inputs["ppes"],
        RevealsConfig(
            "lake", 300, iterations=4, stochastic=True, retain_samples=True, seed=seed
        ),
    )
    np.testing.assert_array_equal(actual.samples, reference.samples)
    expected_seed = seed if isinstance(seed, list) else 42
    assert actual.manifest.as_dict()["seed"] == expected_seed


@pytest.mark.parametrize("kind", ["reveals", "love", "regional_draws", "paired"])
@pytest.mark.parametrize("make_seed", [list, np.array])
def test_mutating_caller_and_exported_seed_cannot_change_configuration(
    kind: str, make_seed: Any
) -> None:
    seed = make_seed([42])
    configuration = config(kind, seed)
    expected = np.random.SeedSequence(configuration.seed).generate_state(8)
    seed[0] = -1
    exported = configuration.as_dict()
    exported["seed"][0] = 3
    assert configuration.as_dict()["seed"] == [42]
    np.testing.assert_array_equal(
        expected, np.random.SeedSequence(configuration.seed).generate_state(8)
    )


def test_paired_child_seeds_and_identity_survive_caller_mutation() -> None:
    local, regional, inputs, rings = load_love_example()
    seed = [42]
    configuration = config("paired", seed)
    before = run_lra(local, regional, inputs["ppes"], rings, configuration)
    seed[0] = -1
    after = run_lra(local, regional, inputs["ppes"], rings, configuration)
    assert before.manifest.scientific_identity() == after.manifest.scientific_identity()
    assert before.regional.manifest.seed == after.regional.manifest.seed
    assert before.local.manifest.seed == after.local.manifest.seed
    assert before.manifest.parameters["seed_contract"] == "numpy-entropy-snapshot-v1"


@pytest.mark.parametrize("seed", [[42], ["42"], ["4_2"], ["42\t"], 42, None])
def test_seed_manifest_schema_accepts_the_emitted_entropy(seed: Any) -> None:
    _, regional, inputs, _ = load_love_example()
    result = run_reveals(regional, inputs["ppes"], config("reveals", seed))
    jsonschema.validate(
        result.manifest.as_dict(), load_schema("run-manifest.schema.json")
    )


@pytest.mark.parametrize("seed", [[-1], [1, 2], [True], [""]])
def test_seed_manifest_schema_rejects_invalid_entropy(seed: Any) -> None:
    _, regional, inputs, _ = load_love_example()
    manifest = run_reveals(
        regional, inputs["ppes"], config("reveals", 42)
    ).manifest.as_dict()
    manifest["seed"] = seed
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(manifest, load_schema("run-manifest.schema.json"))


@pytest.mark.parametrize("kind", ["reveals", "love"])
def test_configuration_export_still_roundtrips(kind: str) -> None:
    original = config(kind, [42])
    reconstructed = type(original)(**original.as_dict())
    assert reconstructed.as_dict() == original.as_dict()


def test_unseeded_manifest_preserves_parameters_without_seed_contract() -> None:
    manifest = build_manifest(
        "multisite", {"source": "draws"}, {}, stochastic=False, seed=None
    )
    assert manifest.parameters == {"source": "draws"}


def test_fraction_and_decimal_seed_normalization_is_exact() -> None:
    from decimal import Decimal
    from fractions import Fraction

    assert config("reveals", Fraction(84, 2)).seed == 42
    assert config("reveals", Decimal("9007199254740993")).seed == 2**53 + 1
    with pytest.raises(ValidationError, match="seed"):
        config("reveals", Fraction(90071992547409931, 10))


def test_numpy_large_seed_provenance_is_exact(tmp_path: Path) -> None:
    _, regional, inputs, _ = load_love_example()
    configuration = RevealsConfig(
        "lake", 300, iterations=2, stochastic=True, seed=cast(Any, np.int64(2**53 + 1))
    )
    result = run_reveals(regional, inputs["ppes"], configuration)
    payload = json.loads(
        result.manifest.write(tmp_path / "numpy-seed.json").read_text()
    )
    assert payload["seed"] == payload["parameters"]["seed"] == 2**53 + 1


def test_float_coercible_object_without_exact_integer_refuses() -> None:
    class FloatOnly:
        def __float__(self) -> float:
            return 42.0

    with pytest.raises(ValidationError, match="seed"):
        config("reveals", FloatOnly())


def test_unseeded_reveals_records_entropy_and_replays() -> None:
    from dataclasses import replace

    _, regional, inputs, _ = load_love_example()
    configuration = RevealsConfig(
        "lake", 300, iterations=4, stochastic=True, retain_samples=True
    )
    first = run_reveals(regional, inputs["ppes"], configuration)
    second = run_reveals(regional, inputs["ppes"], configuration)
    assert first.manifest.seed is None
    assert type(first.manifest.parameters["effective_rng_entropy"]) is int
    assert first.manifest.scientific_identity() != second.manifest.scientific_identity()
    replay = run_reveals(
        regional,
        inputs["ppes"],
        replace(configuration, seed=first.manifest.parameters["effective_rng_entropy"]),
    )
    np.testing.assert_array_equal(first.samples, replay.samples)


@pytest.mark.parametrize("coupled", [True, False])
def test_unseeded_paired_children_record_replayable_entropy(coupled: bool) -> None:
    from dataclasses import replace

    local, regional, inputs, rings = load_love_example()
    configuration = replace(config("paired", None), couple_regional_draws=coupled)
    first = run_lra(local, regional, inputs["ppes"], rings, configuration)
    second = run_lra(local, regional, inputs["ppes"], rings, configuration)
    assert first.manifest.scientific_identity() != second.manifest.scientific_identity()
    assert type(first.regional.manifest.parameters["effective_rng_entropy"]) is int
    assert type(first.local.manifest.parameters["effective_rng_entropy"]) is int
    replay_config = replace(
        configuration,
        reveals=replace(
            configuration.reveals,
            seed=first.regional.manifest.parameters["effective_rng_entropy"],
        ),
        love=replace(
            configuration.love,
            seed=first.local.manifest.parameters["effective_rng_entropy"],
        ),
    )
    replay = run_lra(local, regional, inputs["ppes"], rings, replay_config)
    np.testing.assert_array_equal(
        first.regional.table.to_numpy(), replay.regional.table.to_numpy()
    )
    np.testing.assert_array_equal(
        first.local.cover["mean"].to_numpy(), replay.local.cover["mean"].to_numpy()
    )


def test_unseeded_series_binds_and_replays_each_child() -> None:
    from dataclasses import replace

    import pandas as pd

    from bijux_pollenomics_lra.workflows.series import run_lra_series

    local, regional, inputs, rings = load_love_example()
    local = pd.concat([local, local], ignore_index=True)
    regional = pd.concat([regional, regional], ignore_index=True)
    local.iloc[:, 0] = [1.0, 2.0]
    regional.iloc[:, 0] = [1.0, 2.0]
    configuration = config("paired", None)
    first = run_lra_series(local, regional, inputs["ppes"], rings, configuration)
    second = run_lra_series(local, regional, inputs["ppes"], rings, configuration)
    assert first.manifest.scientific_identity() != second.manifest.scientific_identity()
    for index, run in enumerate(first.runs.values()):
        regional_seed = run.regional.manifest.parameters["effective_rng_entropy"]
        local_seed = run.local.manifest.parameters["effective_rng_entropy"]
        replay_config = replace(
            configuration,
            reveals=replace(configuration.reveals, seed=regional_seed),
            love=replace(configuration.love, seed=local_seed),
        )
        replay = run_lra(
            local.iloc[[index]],
            regional.iloc[[index]],
            inputs["ppes"],
            rings,
            replay_config,
        )
        np.testing.assert_array_equal(
            run.regional.table.to_numpy(), replay.regional.table.to_numpy()
        )
        np.testing.assert_array_equal(
            run.local.cover["mean"].to_numpy(), replay.local.cover["mean"].to_numpy()
        )


def test_unseeded_deterministic_reveals_does_not_invent_entropy() -> None:
    _, regional, inputs, _ = load_love_example()
    result = run_reveals(
        regional, inputs["ppes"], RevealsConfig("lake", 300, stochastic=False)
    )
    assert result.manifest.seed is None
    assert "effective_rng_entropy" not in result.manifest.parameters


def test_unseeded_optimized_love_captures_rng_with_deterministic_pollen() -> None:
    from dataclasses import replace

    from bijux_pollenomics_lra.workflows.local import run_love

    local, regional, inputs, rings = load_love_example()
    land = rings["terrestrial"] > 0
    land.iloc[0] = True
    rings["ring"] = np.pi * (rings["outer"] ** 2 - rings["inner"] ** 2)
    rings["terrestrial"] = rings["ring"] * land
    configuration = LoveConfig(
        "optimized",
        "lake",
        300,
        12.9,
        1,
        repeats=1,
        stochastic=False,
        optimized_profile="ring-taxon-preserving",
        optimizer_iterations=10,
        optimizer_max_evaluations=5000,
        optimizer_tolerance=1.0,
    )
    first = run_love(local, regional, inputs["ppes"], rings, configuration)
    entropy = first.manifest.parameters["effective_rng_entropy"]
    assert first.manifest.seed is None and type(entropy) is int
    assert first.manifest.stochastic is False
    replay = run_love(
        local, regional, inputs["ppes"], rings, replace(configuration, seed=entropy)
    )
    np.testing.assert_array_equal(
        first.cover["mean"].to_numpy(), replay.cover["mean"].to_numpy()
    )


def test_supplied_analytical_draws_do_not_add_unused_entropy() -> None:
    from bijux_pollenomics_lra.workflows.local import run_love

    local, regional, inputs, rings = load_love_example()
    n_taxa = len(local.columns) - 1
    configuration = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=True
    )
    kwargs: dict[str, Any] = {
        "regional_cover_draws": np.full((2, n_taxa), 1 / n_taxa),
        "local_ppe_draws": np.ones((2, 10, n_taxa)),
        "local_count_draws": np.ones((2, 10, n_taxa)),
    }
    first = run_love(local, regional, inputs["ppes"], rings, configuration, **kwargs)
    second = run_love(local, regional, inputs["ppes"], rings, configuration, **kwargs)
    assert "effective_rng_entropy" not in first.manifest.parameters
    assert first.manifest.scientific_identity() == second.manifest.scientific_identity()


def test_generated_entropy_survives_written_manifest(tmp_path: Path) -> None:
    _, regional, inputs, _ = load_love_example()
    result = run_reveals(
        regional, inputs["ppes"], RevealsConfig("lake", 300, iterations=2)
    )
    destination = result.write(tmp_path / "result")
    payload = json.loads((destination / "run_manifest.json").read_text())
    assert payload["seed"] is None
    assert (
        payload["parameters"]["effective_rng_entropy"]
        == result.manifest.parameters["effective_rng_entropy"]
    )
    jsonschema.validate(payload, load_schema("run-manifest.schema.json"))


@pytest.mark.parametrize("kind", ["reveals", "love", "regional_draws", "paired"])
@pytest.mark.parametrize(
    "seed",
    [
        [[42]],
        ((42,),),
        np.array([[42]]),
        [np.array([42])],
        [np.array(42)],
        [pd.Series([42])],
    ],
)
def test_nested_entropy_is_refused_without_aliasing_caller(
    kind: str, seed: Any
) -> None:
    before = np.asarray(seed).copy()
    with pytest.raises(ValidationError, match="nested.*seed|seed.*nested"):
        config(kind, seed)
    np.testing.assert_array_equal(np.asarray(seed), before)


def test_flat_seed_export_mutation_does_not_change_regional_draws() -> None:
    _, regional, inputs, _ = load_love_example()
    seed = [42]
    configuration = RevealsConfig(
        "lake", 300, iterations=4, stochastic=True, retain_samples=True, seed=seed
    )
    expected = run_reveals(regional, inputs["ppes"], configuration)
    cast(list[int], configuration.as_dict()["seed"])[0] = 43
    seed[0] = 44
    actual = run_reveals(regional, inputs["ppes"], configuration)
    np.testing.assert_array_equal(actual.samples, expected.samples)
    assert actual.manifest.as_dict()["seed"] == [42]


@pytest.mark.parametrize("kind", ["reveals", "love", "regional_draws", "paired"])
def test_mutating_scalar_series_cannot_change_configuration(kind: str) -> None:
    seed = pd.Series([42])
    configuration = config(kind, seed)
    expected = np.random.SeedSequence(configuration.seed).generate_state(8)
    seed.iloc[0] = 43
    assert type(configuration.seed) is int and configuration.seed == 42
    assert configuration.as_dict()["seed"] == 42
    np.testing.assert_array_equal(
        expected, np.random.SeedSequence(configuration.seed).generate_state(8)
    )
