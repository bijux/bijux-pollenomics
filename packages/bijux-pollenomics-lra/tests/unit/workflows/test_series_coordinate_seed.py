"""Coordinate-keyed series streams remain stable under unrelated row changes."""

from dataclasses import replace
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    LoveConfig,
    LRAConfig,
    RevealsConfig,
    run_lra_series,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import series
from bijux_pollenomics_lra.workflows.paired import _seed_from_sequence

PROFILE = "coordinate-rational-sha256-v1"


def test_series_coordinate_change_refuses_before_publication(tmp_path: Path) -> None:
    local, regional, params, rings, config = _inputs()
    result = run_lra_series(local, regional, params, rings, config)
    result.runs = {"wrong": next(iter(result.runs.values()))}
    destination = tmp_path / "changed-series"
    with pytest.raises(ValueError, match="series computation content"):
        result.write(destination)
    assert not destination.exists()


def test_unverified_child_marks_series_unverified(tmp_path: Path) -> None:
    local, regional, params, rings, config = _inputs()
    result = run_lra_series(local, regional, params, rings, config)
    result.runs["100"].local.cover["mean"].iloc[0, 0] = 123.0
    destination = result.write(tmp_path / "unverified-series", allow_unverified=True)
    series = json.loads((destination / "computation_content_identity.json").read_text())
    paired = json.loads((destination / "samples/100/product_manifest.json").read_text())
    assert series["status"] == "unverified"
    assert paired["computation_content_identity"]["status"] == "unverified"


def _inputs() -> tuple[
    pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, LRAConfig
]:
    local, regional, params, rings = load_love_example()
    local = pd.concat([local, local], ignore_index=True)
    regional = pd.concat([regional, regional], ignore_index=True)
    local.iloc[:, 0] = [100, 200]
    regional.iloc[:, 0] = [100, 200]
    config = LRAConfig(
        RevealsConfig("lake", 300, iterations=4, stochastic=True, retain_samples=True),
        LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            10,
            repeats=2,
            stochastic=True,
            retain_samples=True,
        ),
        seed=42,
    )
    return local, regional, params["ppes"], rings, config


def test_coordinate_seeds_survive_permutation_and_insertion() -> None:
    local, regional, params, rings, config = _inputs()
    original = run_lra_series(
        local, regional, params, rings, config, series_seed_profile=PROFILE
    )
    reordered = run_lra_series(
        local.iloc[::-1],
        regional.iloc[::-1],
        params,
        rings,
        config,
        series_seed_profile=PROFILE,
    )
    extended_local = pd.concat([local.iloc[[0]], local], ignore_index=True)
    extended_regional = pd.concat([regional.iloc[[1]], regional], ignore_index=True)
    extended_local.iloc[0, 0] = 300
    extended_regional.iloc[0, 0] = 300
    extended = run_lra_series(
        extended_local,
        extended_regional,
        params,
        rings,
        config,
        series_seed_profile=PROFILE,
    )
    assert original.manifest.parameters["series_seed_profile"] == PROFILE
    assert (
        original.manifest.parameters["series_seed_coordinate_semantics"]
        == "numeric_pairing_key_only"
    )
    for key in ("100", "200"):
        for candidate in (reordered, extended):
            assert (
                original.runs[key].regional.manifest.seed
                == candidate.runs[key].regional.manifest.seed
            )
            assert (
                original.runs[key].local.manifest.seed
                == candidate.runs[key].local.manifest.seed
            )
            np.testing.assert_array_equal(
                original.runs[key].regional.samples,
                candidate.runs[key].regional.samples,
            )
            np.testing.assert_array_equal(
                original.runs[key].local.samples["cover"],
                candidate.runs[key].local.samples["cover"],
            )


def test_default_position_profile_keeps_historical_allocation() -> None:
    local, regional, params, rings, config = _inputs()
    first = run_lra_series(local, regional, params, rings, config)
    reversed_rows = run_lra_series(
        local.iloc[::-1], regional.iloc[::-1], params, rings, config
    )
    assert first.runs["100"].regional.manifest.seed == 2842407126
    assert reversed_rows.runs["100"].regional.manifest.seed == 2498773772
    assert "series_seed_profile" not in first.manifest.parameters


def test_coordinate_profile_requires_seed_and_refuses_collision_before_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings, config = _inputs()
    with pytest.raises(ValidationError, match="require a parent seed"):
        run_lra_series(
            local,
            regional,
            params,
            rings,
            replace(config, seed=None),
            series_seed_profile=PROFILE,
        )
    with pytest.raises(ValidationError, match="Unknown LRA series seed profile"):
        run_lra_series(
            local, regional, params, rings, config, series_seed_profile="other"
        )
    monkeypatch.setattr(series, "_coordinate_child_seed", lambda *_: 7)
    monkeypatch.setattr(series, "run_lra", lambda *_a, **_kw: pytest.fail("model ran"))
    with pytest.raises(ValidationError, match="seeds collide") as error:
        run_lra_series(
            local, regional, params, rings, config, series_seed_profile=PROFILE
        )
    assert error.value.reason_code == "series_seed_collision"


def test_equivalent_seed_entropy_and_exact_coordinate_identity() -> None:
    seed_a = series._coordinate_child_seed(42, (1, 2))
    seed_b = series._coordinate_child_seed((42,), (1, 2))
    assert seed_a == seed_b
    assert seed_a != series._coordinate_child_seed(42, (1, 3))
    assert seed_a != series._coordinate_child_seed(43, (1, 2))


def test_distinct_child_seeds_with_colliding_stage_seeds_refuse_before_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings, config = _inputs()
    assert series._coordinate_child_seed(42, (100, 1)) != series._coordinate_child_seed(
        42, (200, 1)
    )
    monkeypatch.setattr(series, "_seed_from_sequence", lambda _: 7)
    monkeypatch.setattr(series, "run_lra", lambda *_a, **_kw: pytest.fail("model ran"))
    with pytest.raises(ValidationError, match="seeds collide"):
        run_lra_series(
            local, regional, params, rings, config, series_seed_profile=PROFILE
        )


def test_equal_exact_coordinates_across_numeric_types_share_streams() -> None:
    local, regional, params, rings, config = _inputs()
    local[local.columns[0]] = pd.Series([1, np.int64(2)], dtype=object)
    regional[regional.columns[0]] = pd.Series([1.0, 2.0], dtype=object)
    first = run_lra_series(
        local, regional, params, rings, config, series_seed_profile=PROFILE
    )
    local[local.columns[0]] = pd.Series([1.0, 2.0], dtype=object)
    regional[regional.columns[0]] = pd.Series([1, np.int64(2)], dtype=object)
    second = run_lra_series(
        local, regional, params, rings, config, series_seed_profile=PROFILE
    )
    for key in ("1", "2"):
        assert (
            first.runs[key].regional.manifest.seed
            == second.runs[key].regional.manifest.seed
        )
        np.testing.assert_array_equal(
            first.runs[key].regional.samples, second.runs[key].regional.samples
        )


def test_positional_final_stage_collision_refuses_before_any_child(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings, config = _inputs()
    local = pd.concat([local.iloc[[0]]] * 2174, ignore_index=True)
    regional = pd.concat([regional.iloc[[0]]] * 2174, ignore_index=True)
    local.iloc[:, 0] = np.arange(2174)
    regional.iloc[:, 0] = np.arange(2174)
    config = replace(config, seed=1192)
    children = [
        _seed_from_sequence(x) for x in np.random.SeedSequence(1192).spawn(2174)
    ]
    final = [
        [_seed_from_sequence(x) for x in np.random.SeedSequence(seed).spawn(2)]
        for seed in children
    ]
    assert children[1719] != children[2173]
    assert final[1719][0] == final[2173][0] == 4128737981
    monkeypatch.setattr(series, "run_lra", lambda *_a, **_kw: pytest.fail("model ran"))
    for _ in range(2):
        with pytest.raises(ValidationError, match="stage seeds collide") as error:
            run_lra_series(local, regional, params, rings, config)
        assert error.value.reason_code == "series_seed_collision"


def test_positional_collision_free_seed_replays_without_changing_historical_streams() -> (
    None
):
    local, regional, params, rings, config = _inputs()
    first = run_lra_series(local, regional, params, rings, config)
    replay = run_lra_series(local, regional, params, rings, config)
    assert first.runs["100"].regional.manifest.seed == 2842407126
    for key in first.runs:
        assert (
            first.runs[key].regional.manifest.seed
            == replay.runs[key].regional.manifest.seed
        )
        assert (
            first.runs[key].local.manifest.seed == replay.runs[key].local.manifest.seed
        )
        np.testing.assert_array_equal(
            first.runs[key].regional.samples, replay.runs[key].regional.samples
        )
        np.testing.assert_array_equal(
            first.runs[key].local.samples["cover"],
            replay.runs[key].local.samples["cover"],
        )
