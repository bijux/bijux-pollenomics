"""Nonnegative LOVE cover assumptions and retained source diagnostics."""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import (
    LoveConfig,
    RegionalDrawLoveConfig,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.local import run_love


@pytest.mark.parametrize(
    "values,expected",
    [
        ([70, 35, -5], [2 / 3, 1 / 3, 0]),
        ([80, 35, -10, -5], [16 / 23, 7 / 23, 0, 0]),
        ([0, -4, 7], [0, 0, 1]),
        ([0.2, 0.3, 0.5], [0.2, 0.3, 0.5]),
        ([1e308, 1e308, -1e308], [0.5, 0.5, 0]),
        ([5e-324, 5e-324, -5e-324], [0.5, 0.5, 0]),
    ],
)
def test_cover_clips_then_closes_without_changing_taxa_or_input(
    values: list[float], expected: list[float]
) -> None:
    from bijux_pollenomics_lra.reconstruction.composition import close_love_cover

    raw = np.array([[values]], dtype=float)
    original = raw.copy()
    result = close_love_cover(raw, np.array([True]))
    np.testing.assert_allclose(result[0, 0], expected, rtol=2e-15, atol=0)
    np.testing.assert_array_equal(raw, original)
    assert result.sum() == pytest.approx(1)


@pytest.mark.parametrize("values", [[0, 0], [-1, -2], [np.nan, 2], [np.inf, 2]])
def test_undefined_supported_cover_refuses_instead_of_inventing_mass(
    values: list[float],
) -> None:
    from bijux_pollenomics_lra.reconstruction.composition import close_love_cover

    with pytest.raises(ValidationError) as failure:
        close_love_cover(np.array([[values]], dtype=float), np.array([True]))
    assert failure.value.reason_code in {
        "nonfinite_love_cover",
        "zero_positive_love_cover",
    }


def test_draw_closure_preserves_missing_rings_and_precedes_aggregation() -> None:
    from bijux_pollenomics_lra.reconstruction.composition import close_love_cover

    raw = np.array([[[np.nan] * 3, [80, 30, -10]], [[np.nan] * 3, [10, 40, 50]]])
    result = close_love_cover(raw, np.array([False, True]))
    assert np.isnan(result[:, 0]).all()
    np.testing.assert_allclose(result[:, 1], [[8 / 11, 3 / 11, 0], [0.1, 0.4, 0.5]])
    np.testing.assert_allclose(result[:, 1].mean(axis=0), [91 / 220, 37 / 110, 0.25])


def test_mixed_draw_failures_are_recorded_per_ring_and_condition_all_taxa() -> None:
    from bijux_pollenomics_lra.reconstruction.composition import condition_love_cover

    raw = np.array(
        [
            [[70, 35, -5], [2, 1, 1]],
            [[0, -1, 0], [0, 1, 1]],
            [[-2, -1, 0], [0, 0, 0]],
        ]
    )
    cover, status = condition_love_cover(raw, np.array([True, True]))
    np.testing.assert_allclose(cover[0, 0], [2 / 3, 1 / 3, 0])
    assert np.isnan(cover[1:, 0]).all()
    assert np.isnan(cover[2, 1]).all()
    assert status.tolist() == [
        ["valid", "valid"],
        ["zero_positive_mass", "valid"],
        ["zero_positive_mass", "zero_positive_mass"],
    ]


def test_all_failed_draws_for_supported_ring_fail_explicitly() -> None:
    from bijux_pollenomics_lra.reconstruction.composition import (
        LoveCoverDrawError,
        condition_love_cover,
    )

    with pytest.raises(LoveCoverDrawError, match="no valid") as failure:
        condition_love_cover(
            np.array([[[0.0, -1.0]], [[np.nan, 1.0]]]), np.array([True])
        )
    assert failure.value.reason_code == "no_valid_love_cover_draws"
    assert failure.value.draw_status[:, 0].tolist() == [
        "zero_positive_mass",
        "nonfinite",
    ]
    assert failure.value.empty_ring_indices == (0,)


def test_nonfinite_draw_refuses_run_with_all_draw_statuses() -> None:
    from bijux_pollenomics_lra.reconstruction.composition import (
        LoveCoverDrawError,
        condition_love_cover,
    )

    with pytest.raises(LoveCoverDrawError) as failure:
        condition_love_cover(
            np.array([[[70.0, 35.0, -5.0]], [[np.nan, 1.0, 2.0]]]),
            np.array([True]),
        )
    assert failure.value.reason_code == "nonfinite_love_cover"
    assert failure.value.empty_ring_indices == ()
    assert failure.value.draw_status[:, 0].tolist() == ["valid", "nonfinite"]


def test_nonfinite_analytical_output_refuses_before_raw_diagnostics_are_published(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import bijux_pollenomics_lra.reconstruction.analytical as analytical
    from bijux_pollenomics_lra.reconstruction.composition import LoveCoverDrawError

    original = analytical._lov_arrays
    calls = 0

    def nonfinite_first(*args: object, **kwargs: object) -> np.ndarray:
        nonlocal calls
        values = original(*args, **kwargs)
        if calls == 0:
            values[0] = np.nan
        calls += 1
        return values

    monkeypatch.setattr(analytical, "_lov_arrays", nonfinite_first)
    local, regional, params, rings = load_love_example()
    config = LoveConfig("analytical", "lake", 300, 12.9, 10, repeats=3, seed=17)
    with pytest.raises(LoveCoverDrawError) as failure:
        run_love(local, regional, params["ppes"], rings, config)
    assert failure.value.reason_code == "nonfinite_love_cover"
    assert (failure.value.draw_status == "nonfinite").sum() == 1


def test_supplied_draw_slots_remain_aligned_after_zero_mass_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.provenance.identity import sha256_object
    import bijux_pollenomics_lra.reconstruction.analytical as analytical

    local, regional, params, rings = load_love_example()
    taxa = len(local.columns) - 1
    repeats, ring_count = 3, 10
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        ring_count,
        repeats=repeats,
        seed=17,
        retain_samples=True,
    )
    regional_draws = np.full((repeats, taxa), 1 / taxa)
    regional_draws[:, 0] = [0.1, 0.2, 0.3]
    regional_draws[:, 1:] = (1 - regional_draws[:, :1]) / (taxa - 1)
    ppe_draws = np.broadcast_to(
        np.array([1.0, 1.1, 1.2])[:, None, None], (repeats, ring_count, taxa)
    ).copy()
    count_draws = np.broadcast_to(
        np.array([20.0, 21.0, 22.0])[:, None, None], (repeats, ring_count, taxa)
    ).copy()
    observed: list[tuple[float, float]] = []
    original = analytical._lov_arrays

    def mark_middle_draw(*args: object, **kwargs: object) -> np.ndarray:
        values = original(*args, **kwargs)
        counts = np.asarray(kwargs["counts"])
        alpha = np.asarray(kwargs["alpha"])
        observed.append((float(counts[0]), float(alpha[0])))
        return np.full_like(values, 0 if counts[0] == 21 else 1)

    monkeypatch.setattr(analytical, "_lov_arrays", mark_middle_draw)
    result = run_love(
        local,
        regional,
        params["ppes"],
        rings,
        config,
        regional_cover_draws=regional_draws,
        local_ppe_draws=ppe_draws,
        local_count_draws=count_draws,
    )
    valid_rings = result.auxiliary["valid_ring"].to_numpy(dtype=bool)
    assert set(observed) == {(20.0, 1.0), (21.0, 1.1), (22.0, 1.2)}
    assert (
        result.auxiliary["cover_draw_status"].to_numpy()[1, valid_rings]
        == "zero_positive_mass"
    ).all()
    assert np.isnan(result.samples["cover"][1, valid_rings]).all()
    assert np.isfinite(result.samples["cover"][[0, 2]][:, valid_rings]).all()
    assert result.manifest.inputs["regional_cover_draws"] == sha256_object(
        regional_draws
    )
    assert result.manifest.inputs["local_ppe_draws"] == sha256_object(ppe_draws)
    assert result.manifest.inputs["local_count_draws"] == sha256_object(count_draws)


@pytest.mark.parametrize("retain", [False, True])
def test_workflow_conditions_mixed_draws_and_persists_failure_accounting(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, retain: bool
) -> None:
    import bijux_pollenomics_lra.workflows.local as local_workflow

    local, regional, params, rings = load_love_example()
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=3, seed=17, retain_samples=retain
    )
    original = local_workflow.LOVEr

    def introduce_failed_draws(*args: object, **kwargs: object) -> object:
        result = original(*args, **kwargs)
        ring = np.flatnonzero(result["valid_ring"].to_numpy())[0]
        result["samples"][:, ring, :] = 0
        result["samples"][:, ring, :3] = [[70, 35, -5], [0, -1, 0], [10, 40, 50]]
        second_ring = np.flatnonzero(result["valid_ring"].to_numpy())[1]
        result["samples"][0, second_ring, :] = 0
        return result

    monkeypatch.setattr(local_workflow, "LOVEr", introduce_failed_draws)
    result = run_love(local, regional, params["ppes"], rings, config)
    ring = np.flatnonzero(result.auxiliary["valid_ring"].to_numpy())[0]
    np.testing.assert_allclose(
        result.cover["mean"].iloc[ring, :3], [23 / 60, 11 / 30, 1 / 4]
    )
    assert (result.cover["mean"].iloc[ring, 3:] == 0).all()
    expected = np.array([[2 / 3, 1 / 3, 0], [0.1, 0.4, 0.5]])
    np.testing.assert_allclose(
        result.cover["q10"].iloc[ring, :3], np.quantile(expected, 0.1, axis=0)
    )
    np.testing.assert_allclose(
        result.cover["q90"].iloc[ring, :3], np.quantile(expected, 0.9, axis=0)
    )
    np.testing.assert_allclose(
        result.cover["sd"].iloc[ring, :3], np.std(expected, axis=0, ddof=1)
    )
    assert result.auxiliary["cover_draw_status"].iloc[:, ring].tolist() == [
        "valid",
        "zero_positive_mass",
        "valid",
    ]
    accounting = result.auxiliary["cover_draw_accounting"].iloc[ring]
    assert (accounting["attempted"], accounting["valid"], accounting["failed"]) == (
        3,
        2,
        1,
    )
    second_ring = np.flatnonzero(result.auxiliary["valid_ring"].to_numpy())[1]
    assert (
        result.auxiliary["cover_draw_status"].iloc[0, second_ring]
        == "zero_positive_mass"
    )
    assert result.auxiliary["cover_draw_status"].iloc[1, second_ring] == "valid"
    assert result.manifest.parameters["cover_draw_accounting"][ring]["failed"] == 1
    if retain:
        assert np.isnan(result.samples["cover"][1, ring]).all()
    else:
        assert not result.samples
    destination = result.write(tmp_path / "conditioned")
    assert (destination / "aux_cover_draw_status.csv").is_file()
    assert (destination / "aux_cover_draw_accounting.csv").is_file()
    contract = json.loads((destination / "result_contract.json").read_text())
    assert contract["cover_conditioning"] == "valid-draws-per-ring"


@pytest.mark.parametrize("retain", [False, True])
def test_actual_workflow_publishes_adjusted_cover_and_retains_source(
    retain: bool, tmp_path: Path
) -> None:
    local, regional, params, rings = load_love_example()
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=4,
        stochastic=True,
        seed=17,
        retain_samples=retain,
    )
    result = run_love(local, regional, params["ppes"], rings, config)
    assert (result.cover["mean"].dropna().to_numpy() >= 0).all()
    np.testing.assert_allclose(result.cover["mean"].dropna().sum(axis=1), 1)
    assert (
        result.manifest.parameters["analytical_cover_policy"] == "clip-and-renormalize"
    )
    assert result.manifest.compatibility_mode == "analytical-love-clip-and-renormalize"
    source = run_love(
        local,
        regional,
        params["ppes"],
        rings,
        replace(config, analytical_cover_policy="source-raw", retain_samples=True),
    )
    assert (source.cover["mean"].to_numpy() < 0).any()
    pd.testing.assert_frame_equal(
        result.auxiliary["raw_cover_mean"], source.cover["mean"]
    )
    assert result.outlier is not None and source.outlier is not None
    pd.testing.assert_series_equal(result.outlier, source.outlier)
    raw = source.samples["cover"]
    valid = source.auxiliary["valid_ring"].to_numpy(dtype=bool)
    clipped = np.maximum(raw, 0)
    expected = clipped / clipped.sum(axis=2, keepdims=True)
    np.testing.assert_allclose(
        result.cover["mean"].loc[valid], expected[:, valid].mean(axis=0)
    )
    np.testing.assert_allclose(
        result.cover["q10"].loc[valid], np.quantile(expected[:, valid], 0.1, axis=0)
    )
    np.testing.assert_allclose(
        result.cover["sd"].loc[valid], np.std(expected[:, valid], axis=0, ddof=1)
    )
    assert bool(result.samples) == retain
    if retain:
        np.testing.assert_allclose(result.samples["cover"], expected, equal_nan=True)
        np.testing.assert_array_equal(result.samples["raw_cover"], raw)
    destination = result.write(tmp_path / "love")
    contract = json.loads((destination / "result_contract.json").read_text())
    assert contract["cover_is_not_clipped"] is False
    assert contract["analytical_cover_policy"] == "clip-and-renormalize"
    assert contract["raw_cover_is_not_clipped"] is True
    assert (destination / "aux_raw_cover_mean.csv").is_file()
    assert source.manifest.compatibility_mode == "disqover-0.9.14"


@pytest.mark.parametrize("kind", [LoveConfig, RegionalDrawLoveConfig])
def test_analytical_cover_policy_rejects_unknown_rules(kind: type) -> None:
    args = ("analytical", "lake", 300, 12.9, 10) if kind is LoveConfig else (12.9, 10)
    with pytest.raises(ValidationError, match="analytical_cover_policy"):
        kind(*args, analytical_cover_policy="absolute-values")
