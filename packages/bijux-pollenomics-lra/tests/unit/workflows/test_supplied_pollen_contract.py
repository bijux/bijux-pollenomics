"""Explicit draw support assertions for fixed-total observed pollen counts."""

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
from bijux_pollenomics_lra.models.supplied_pollen import validate_fixed_total_pollen
from bijux_pollenomics_lra.resources.examples import load_love_example

PROFILE = "fixed-total-counts-v1"


def _inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    local, regional, params, rings = load_love_example()
    local = local.iloc[:, :4].copy()
    regional = regional.iloc[:, :4].copy()
    local.iloc[0, 1:] = [5, 3, 0]
    regional.iloc[0, 1:] = [5, 3, 0]
    return local, regional, params["ppes"].iloc[:3].copy(), rings


def test_reveals_fixed_total_draws_record_declaration_and_legacy_remains_available() -> (
    None
):
    _, regional, params, _ = _inputs()
    config = RevealsConfig(
        "lake", 300, iterations=2, stochastic=False, retain_samples=True
    )
    good = np.array([[[5, 3, 0], [4, 4, 0]]])
    result = run_reveals(
        regional,
        params,
        config,
        pollen_draws=good,
        input_ownership="snapshot",
        supplied_pollen_contract=PROFILE,
    )
    assert result.manifest.parameters["supplied_pollen_contract"] == PROFILE
    assert result.manifest.parameters["supplied_pollen_origin"] == "caller_supplied"
    assert result.manifest.parameters["supplied_pollen_sampling_law"] == "unverified"
    bad = np.array([[[1, 1, 1], [1, 1, 1]]])
    legacy = run_reveals(regional, params, config, pollen_draws=bad)
    assert "supplied_pollen_contract" not in legacy.manifest.parameters
    assert "supplied_pollen_sampling_law" not in legacy.manifest.parameters
    with pytest.raises(ValidationError, match="total"):
        run_reveals(
            regional,
            params,
            config,
            pollen_draws=bad,
            input_ownership="snapshot",
            supplied_pollen_contract=PROFILE,
        )


@pytest.mark.parametrize("shared", [False, True])
def test_analytical_love_checks_each_repeat_and_ring(shared: bool) -> None:
    local, regional, params, rings = _inputs()
    profile = "shared-local-repeat-v1" if shared else "source-per-ring-v1"
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        10,
        repeats=2,
        stochastic=False,
        retain_samples=True,
        local_draw_profile=profile,
    )
    row = np.array([4, 4, 0])
    good = np.tile(row, (2, 1)) if shared else np.tile(row, (2, 10, 1))
    result = run_love(
        local,
        regional,
        params,
        rings,
        config,
        local_count_draws=good,
        input_ownership="snapshot",
        supplied_pollen_contract=PROFILE,
    )
    assert result.manifest.parameters["supplied_pollen_contract"] == PROFILE
    assert result.manifest.parameters["supplied_pollen_origin"] == "caller_supplied"
    assert result.manifest.parameters["supplied_pollen_sampling_law"] == "unverified"
    altered = good.copy()
    altered.reshape(-1, 3)[0] = [4, 3, 1]
    with pytest.raises(ValidationError, match="unsupported taxon"):
        run_love(
            local,
            regional,
            params,
            rings,
            config,
            local_count_draws=altered,
            input_ownership="snapshot",
            supplied_pollen_contract=PROFILE,
        )


@pytest.mark.parametrize(
    "values", [[4.5, 3.5, 0], [4, 3, 0], [4, 3, 1], [True, 7, 0], [2**53 + 1, 0, 0]]
)
def test_invalid_declared_draws_refuse(values: list[object]) -> None:
    with pytest.raises(ValidationError):
        validate_fixed_total_pollen([[5, 3, 0]], [[values]], (1, 1, 3))


def test_declaration_requires_explicit_snapshot_and_draws() -> None:
    local, regional, params, rings = _inputs()
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=1, stochastic=False
    )
    with pytest.raises(ValidationError, match="snapshot ownership"):
        run_love(
            local,
            regional,
            params,
            rings,
            config,
            local_count_draws=np.tile([5, 3, 0], (1, 10, 1)),
            supplied_pollen_contract=PROFILE,
        )
    with pytest.raises(ValidationError, match="explicit draws"):
        run_reveals(
            regional,
            params,
            RevealsConfig("lake", 300),
            input_ownership="snapshot",
            supplied_pollen_contract=PROFILE,
        )


def test_optimized_love_validates_positional_draws_and_preserves_bool_identity() -> (
    None
):
    local, regional, params, _ = _inputs()
    inner = np.array([10.0, 30.0, 100.0])
    outer = np.array([30.0, 100.0, 500.0])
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
        repeats=2,
        stochastic=False,
        optimized_profile="ring-taxon-preserving",
        ring_identity_profile="ordered-ring-id-v1",
    )
    result = run_love(
        local,
        regional,
        params,
        rings,
        config,
        local_count_draws=np.array([[5, 3, 0], [4, 4, 0]]),
        replay_candidates=np.array([[0.2, 0.4, 0.4]]),
        input_ownership="snapshot",
        supplied_pollen_contract=PROFILE,
    )
    assert result.manifest.parameters["supplied_pollen_contract"] == PROFILE
    assert result.manifest.parameters["supplied_pollen_origin"] == "caller_supplied"
    assert result.manifest.parameters["supplied_pollen_sampling_law"] == "unverified"
    assert result.cover["mean"].index.tolist() == ["ring_1"]
    assert result.auxiliary["ring_geometry"].index.tolist() == [
        "ring_1",
        "ring_2",
        "ring_3",
    ]
    assert result.auxiliary["optimizer_axis"]["ring_id"].tolist() == [
        "ring_1",
        "ring_1",
    ]
    local.iloc[0, 1:] = [1, 7, 0]
    with pytest.raises(ValidationError, match="numeric scalars"):
        run_love(
            local,
            regional,
            params,
            rings,
            config,
            local_count_draws=[[True, 7, 0], [1, 7, 0]],
            replay_candidates=np.array([[0.2, 0.4, 0.4]]),
            input_ownership="snapshot",
            supplied_pollen_contract=PROFILE,
        )


def test_reveals_checks_each_sample_and_uses_its_declared_draws() -> None:
    _, regional, params, _ = _inputs()
    second = regional.copy()
    second[second.columns[0]] = 999999
    second.iloc[0, 1:] = [2, 6, 0]
    pollen = pd.concat([regional, second], ignore_index=True)
    draws = np.array([[[5, 3, 0], [4, 4, 0]], [[2, 6, 0], [3, 5, 0]]])
    config = RevealsConfig(
        "lake", 300, iterations=2, stochastic=False, retain_samples=True
    )
    result = run_reveals(
        pollen,
        params,
        config,
        pollen_draws=draws,
        input_ownership="snapshot",
        supplied_pollen_contract=PROFILE,
    )
    assert result.samples is not None
    assert result.samples.shape == (2, 2, 3)
    assert not np.array_equal(result.samples[1, 0], result.samples[1, 1])
    draws[1, 1] = [1, 6, 0]
    with pytest.raises(ValidationError, match="total"):
        run_reveals(
            pollen,
            params,
            config,
            pollen_draws=draws,
            input_ownership="snapshot",
            supplied_pollen_contract=PROFILE,
        )


def test_supplied_pollen_helpers_reject_masks_before_coercion() -> None:
    from bijux_pollenomics_lra.models.supplied_pollen import validate_percentage_pollen

    masked = np.ma.array([60, 40], mask=[True, False])
    with pytest.raises(ValidationError, match="masked"):
        validate_percentage_pollen(masked, (2,))
    with pytest.raises(ValidationError, match="masked"):
        validate_percentage_pollen([masked], (1, 2))
    with pytest.raises(ValidationError, match="masked"):
        validate_fixed_total_pollen([[60, 40]], [[masked]], (1, 1, 2))
    with pytest.raises(ValidationError, match="masked"):
        validate_fixed_total_pollen([masked], [[[60, 40]]], (1, 1, 2))
    validate_percentage_pollen(np.ma.array([60, 40], mask=False), (2,))
    validate_fixed_total_pollen([[60, 40]], [[[60, 40]]], (1, 1, 2))


def test_fixed_total_helper_refuses_collapsed_sample_taxon_axes() -> None:
    with pytest.raises(ValidationError, match="axes"):
        validate_fixed_total_pollen([[1, 2], [3, 4]], [3, 7], (2,))
    with pytest.raises(ValidationError, match="axes"):
        validate_fixed_total_pollen([[1, 2]], 3, ())


@pytest.mark.parametrize("profile", [PROFILE, "percentage-composition-v1"])
def test_snapshot_consumers_refuse_masked_declared_draws(profile: str) -> None:
    local, regional, params, rings = _inputs()
    values = [5, 3, 0] if profile == PROFILE else [60, 40, 0]
    regional_draws = np.ma.array([[values]], mask=[[[True, False, False]]])
    with pytest.raises(ValidationError):
        run_reveals(
            regional,
            params,
            RevealsConfig("lake", 300, iterations=1, stochastic=False),
            pollen_draws=regional_draws,
            input_ownership="snapshot",
            supplied_pollen_contract=profile,
        )
    local_draws = np.ma.array(
        np.tile(values, (1, 10, 1)),
        mask=np.tile([True, False, False], (1, 10, 1)),
    )
    with pytest.raises(ValidationError):
        run_love(
            local,
            regional,
            params,
            rings,
            LoveConfig(
                "analytical", "lake", 300, 12.9, 10, repeats=1, stochastic=False
            ),
            local_count_draws=local_draws,
            input_ownership="snapshot",
            supplied_pollen_contract=profile,
        )


def test_snapshot_consumers_refuse_collapsed_declared_draws() -> None:
    local, regional, params, rings = _inputs()
    with pytest.raises(ValidationError):
        run_reveals(
            regional,
            params,
            RevealsConfig("lake", 300, iterations=1, stochastic=False),
            pollen_draws=np.array([5, 3, 0]),
            input_ownership="snapshot",
            supplied_pollen_contract=PROFILE,
        )
    with pytest.raises(ValidationError):
        run_love(
            local,
            regional,
            params,
            rings,
            LoveConfig(
                "analytical", "lake", 300, 12.9, 10, repeats=1, stochastic=False
            ),
            local_count_draws=np.array([5, 3, 0]),
            input_ownership="snapshot",
            supplied_pollen_contract=PROFILE,
        )
