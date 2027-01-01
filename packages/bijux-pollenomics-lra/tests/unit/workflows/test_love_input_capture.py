"""Standalone LOVE capture preserves consumed inputs and authenticated draw linkage."""

from collections.abc import Callable
from typing import Any, cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import (
    LoveConfig,
    RegionalDrawLoveConfig,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.regional_draw_source import (
    RegionalCoverDrawSource,
    regional_parameter_sha256,
)
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows import local as workflow


def test_snapshot_keeps_supplied_inputs_after_caller_mutation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, data, rings = load_love_example()
    params = data["ppes"]
    taxa = len(local.columns) - 1
    regional_draws = np.full((2, taxa), 1 / taxa)
    ppe_draws = np.ones((2, 10, taxa))
    count_draws = np.full((2, 10, taxa), 10.0)
    cfg = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=2,
        stochastic=False,
        analytical_cover_policy="source-raw",
    )
    originals = {
        "local_pollen": sha256_object(local),
        "regional_pollen": sha256_object(regional),
        "params": sha256_object(params),
        "rings": sha256_object(rings),
        "regional_cover_draws": sha256_object(regional_draws),
        "local_ppe_draws": sha256_object(ppe_draws),
        "local_count_draws": sha256_object(count_draws),
    }
    kwargs: dict[str, Any] = {
        "regional_cover_draws": regional_draws,
        "local_ppe_draws": ppe_draws,
        "local_count_draws": count_draws,
    }
    expected = workflow.run_love(
        local, regional, params, rings, cfg, input_ownership="snapshot", **kwargs
    )
    original = cast(Callable[..., Any], cast(Any, workflow).LOVEr)

    def mutate_after_math(*args: Any, **options: Any) -> Any:
        result = original(*args, **options)
        cast(Any, local).iloc[0, 1] += 10
        cast(Any, regional).iloc[0, 1] += 10
        params.loc[params.index[0], "ppe"] *= 2
        rings.loc[rings.index[0], "outer"] += 0.01
        regional_draws[0, 0] = 0.9
        ppe_draws[0, 0, 0] = 9
        count_draws[0, 0, 0] = 99
        return result

    monkeypatch.setattr(workflow, "LOVEr", mutate_after_math)
    actual = workflow.run_love(
        local, regional, params, rings, cfg, input_ownership="snapshot", **kwargs
    )
    pd.testing.assert_frame_equal(actual.cover["mean"], expected.cover["mean"])
    assert actual.manifest.inputs == originals
    assert actual.manifest.parameters["input_ownership"] == "snapshot"


def test_draw_source_snapshot_keeps_sealed_draw_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, _, data, rings = load_love_example()
    draws = np.full((2, len(local.columns) - 1), 0.1)
    source = RegionalCoverDrawSource(
        values=draws,
        taxon_ids=tuple(local.columns[1:]),
        bin_id="bin",
        younger_bp=1250,
        older_bp=1750,
        draw_ids=(0, 1),
        regional_site_ids=("a", "b"),
        eligible_site_ids=("a", "b"),
        parent_manifest_sha256="a" * 64,
        draw_member_sha256="b" * 64,
        selected_tensor_sha256=sha256_object(draws),
        diagnostic_prefix=True,
        regional_parameter_sha256=regional_parameter_sha256(
            tuple(local.columns[1:]),
            data["ppes"]["ppe"].to_numpy(),
            data["ppes"]["fallspeed"].to_numpy(),
        ),
    )
    cfg = RegionalDrawLoveConfig(
        12.9, 3, repeats=2, stochastic=False, analytical_cover_policy="source-raw"
    )
    supported_rings = rings.iloc[8:11].copy()
    ppe_draws = np.ones((2, 3, len(source.taxon_ids)))
    count_draws = np.full((2, 3, len(source.taxon_ids)), 10.0)
    from dataclasses import replace

    class CustomString(str):
        pass

    nonordinary_source = replace(source, bin_id=CustomString("bin"))
    with pytest.raises(ValidationError, match="ordinary draw source identifiers"):
        workflow.run_love_from_regional_draws(
            local,
            nonordinary_source,
            data["ppes"],
            supported_rings,
            cfg,
            local_site_id="a",
            local_sample_id="x",
            input_ownership="snapshot",
        )
    original = cast(Callable[..., Any], cast(Any, workflow).LOVEr)

    def verify_link_and_mutate(*args: Any, **options: Any) -> Any:
        captured_source = options["draw_source"]
        assert captured_source is not source
        assert options["regional_cover_draws"] is captured_source.values
        assert captured_source.as_provenance() == source.as_provenance()
        assert not captured_source.values.flags.writeable
        result = original(*args, **options)
        cast(Any, local).iloc[0, 1] += 10
        data["ppes"].loc[data["ppes"].index[0], "ppe"] *= 2
        cast(Any, supported_rings).loc[supported_rings.index[0], "outer"] += 0.01
        ppe_draws[0, 0, 0] = 9
        count_draws[0, 0, 0] = 99
        return result

    before = {
        "local_pollen": sha256_object(local),
        "params": sha256_object(data["ppes"]),
        "rings": sha256_object(supported_rings),
        "local_ppe_draws": sha256_object(ppe_draws),
        "local_count_draws": sha256_object(count_draws),
    }
    provenance = source.as_provenance()
    monkeypatch.setattr(workflow, "LOVEr", verify_link_and_mutate)
    actual = workflow.run_love_from_regional_draws(
        local,
        source,
        data["ppes"],
        supported_rings,
        cfg,
        local_site_id="a",
        local_sample_id="x",
        local_ppe_draws=ppe_draws,
        local_count_draws=count_draws,
        input_ownership="snapshot",
    )
    assert {k: actual.manifest.inputs[k] for k in before} == before
    assert (
        actual.manifest.inputs["regional_cover_draws"] == source.selected_tensor_sha256
    )
    assert actual.manifest.parameters["regional_draw_source"] == provenance
    assert actual.manifest.parameters["input_ownership"] == "snapshot"
    assert not source.values.flags.writeable


def test_borrowed_default_and_bad_ownership() -> None:
    local, regional, data, rings = load_love_example()
    cfg = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=2,
        stochastic=False,
        analytical_cover_policy="source-raw",
    )
    assert (
        "input_ownership"
        not in workflow.run_love(
            local, regional, data["ppes"], rings, cfg
        ).manifest.parameters
    )
    with pytest.raises(ValidationError, match="ownership"):
        workflow.run_love(
            local, regional, data["ppes"], rings, cfg, input_ownership="bad"
        )


def test_snapshot_rejects_unowned_metadata_before_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, data, rings = load_love_example()
    rings.attrs["unit"] = {"distance": "m"}
    cfg = LoveConfig("analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False)
    monkeypatch.setattr(workflow, "LOVEr", lambda *_a, **_kw: pytest.fail("executed"))
    with pytest.raises(ValidationError, match="snapshot.*metadata"):
        workflow.run_love(
            local, regional, data["ppes"], rings, cfg, input_ownership="snapshot"
        )


def test_snapshot_keeps_optimized_replay_candidates_after_mutation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, data, rings = load_love_example()
    land = rings["terrestrial"] > 0
    rings["ring"] = np.pi * (rings["outer"] ** 2 - rings["inner"] ** 2)
    rings["terrestrial"] = rings["ring"] * land
    candidates = np.full((1, len(local.columns) - 1), 0.1)
    digest = sha256_object(candidates)
    cfg = LoveConfig(
        "optimized",
        "lake",
        300,
        12.9,
        10,
        repeats=2,
        stochastic=False,
        optimized_profile="ring-taxon-preserving",
    )
    original = cast(Callable[..., Any], cast(Any, workflow).LOVEoptim)

    def mutate_after_math(*args: Any, **options: Any) -> Any:
        result = original(*args, **options)
        candidates[0, 0] = 0.9
        return result

    monkeypatch.setattr(workflow, "LOVEoptim", mutate_after_math)
    result = workflow.run_love(
        local,
        regional,
        data["ppes"],
        rings,
        cfg,
        replay_candidates=candidates,
        input_ownership="snapshot",
    )
    assert result.manifest.inputs["replay_candidates"] == digest
    assert result.manifest.parameters["input_ownership"] == "snapshot"


def test_snapshot_rejects_detached_draw_tensor_before_calculation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, _, data, rings = load_love_example()
    draws = np.full((2, len(local.columns) - 1), 0.1)
    source = RegionalCoverDrawSource(
        values=draws,
        taxon_ids=tuple(local.columns[1:]),
        bin_id="bin",
        younger_bp=1250,
        older_bp=1750,
        draw_ids=(0, 1),
        regional_site_ids=("a", "b"),
        eligible_site_ids=("a", "b"),
        parent_manifest_sha256="a" * 64,
        draw_member_sha256="b" * 64,
        selected_tensor_sha256=sha256_object(draws),
        diagnostic_prefix=True,
    )
    cfg = RegionalDrawLoveConfig(12.9, 3, repeats=2, stochastic=False)
    monkeypatch.setattr(workflow, "LOVEr", lambda *_a, **_kw: pytest.fail("executed"))
    with pytest.raises(ValidationError, match="exact authenticated draw source"):
        workflow.run_love(
            local,
            None,
            data["ppes"],
            rings.iloc[8:11],
            cfg,
            regional_cover_draws=source.values.copy(),
            _draw_source=source,
            _local_site_id="a",
            _local_sample_id="x",
            input_ownership="snapshot",
        )


@pytest.mark.parametrize("kind", ["masked", "metadata"])
def test_snapshot_rejects_unsupported_draw_arrays_before_calculation(
    kind: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, data, rings = load_love_example()
    shape = (2, 10, len(local.columns) - 1)
    draws = (
        np.ma.array(np.ones(shape), mask=True)
        if kind == "masked"
        else np.ones(shape, dtype=np.dtype("f8", metadata={"unit": "count"}))
    )
    cfg = LoveConfig("analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False)
    monkeypatch.setattr(workflow, "LOVEr", lambda *_a, **_kw: pytest.fail("executed"))
    with pytest.raises(ValidationError, match="snapshot"):
        workflow.run_love(
            local,
            regional,
            data["ppes"],
            rings,
            cfg,
            local_count_draws=draws,
            input_ownership="snapshot",
        )


def test_love_snapshot_string_backends_preserve_values_and_identity() -> None:
    pytest.importorskip("pyarrow")
    results = []
    for storage in ("python", "pyarrow"):
        local, regional, data, rings = load_love_example()
        params = data["ppes"]
        for frame in (local, regional, params, rings):
            frame.columns = pd.Index(frame.columns, dtype=f"string[{storage}]")
        cfg = LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            10,
            repeats=2,
            stochastic=False,
            analytical_cover_policy="source-raw",
        )
        results.append(
            workflow.run_love(
                local, regional, params, rings, cfg, input_ownership="snapshot"
            )
        )
    pd.testing.assert_frame_equal(
        results[0].cover["mean"], results[1].cover["mean"], check_column_type=False
    )
    assert (
        results[0].manifest.parameters["typed_input_identity"]
        == results[1].manifest.parameters["typed_input_identity"]
    )


@pytest.mark.parametrize(
    "fall_speed_profile",
    ["disqover-0.9.14-wrapper-v1", "landclimii-2016-gpm-neutral-analytical-v1"],
)
def test_snapshot_preserves_analytical_profile_results(fall_speed_profile: str) -> None:
    pollen = pd.DataFrame({"coordinate": [0], "A": [5], "B": [5]})
    params = pd.DataFrame(
        {
            "Taxon": ["A", "B"],
            "ppe": [1.0, 1.0],
            "ppe.error": [0.0, 0.0],
            "fallspeed": [0.03, 0.03],
        }
    )
    area = np.pi * (40.0**2 - 11.0**2)
    rings = pd.DataFrame(
        {
            "inner": [11.0],
            "outer": [40.0],
            "mean": [25.5],
            "ring": [area],
            "terrestrial": [area],
        }
    )
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        20.0,
        1,
        distance_weighting="gpm neutral",
        repeats=1,
        stochastic=False,
        analytical_cover_policy="source-raw",
        fall_speed_profile=fall_speed_profile,
    )
    draws = [[0.5, 0.5]]
    borrowed = workflow.run_love(
        pollen, pollen, params, rings, config, regional_cover_draws=draws
    )
    captured = workflow.run_love(
        pollen,
        pollen,
        params,
        rings,
        config,
        regional_cover_draws=draws,
        input_ownership="snapshot",
    )
    assert borrowed.cover.keys() == captured.cover.keys()
    for key in borrowed.cover:
        pd.testing.assert_frame_equal(
            borrowed.cover[key], captured.cover[key], check_exact=True
        )
    assert borrowed.manifest.inputs == captured.manifest.inputs
    assert captured.manifest.parameters["fall_speed_profile"] == fall_speed_profile
