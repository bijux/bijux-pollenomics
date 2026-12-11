"""Refuse source R dimension drops without copying cross-taxon recycling."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal, localcontext
from typing import Any, NoReturn

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    LoveConfig,
    LRAConfig,
    RevealsConfig,
    ValidationError,
    run_love,
    run_lra,
    run_lra_series,
    run_reveals,
)
from bijux_pollenomics_lra.models.configuration import OptimizedLoveProfile
from bijux_pollenomics_lra.models.results import LoveResult
from bijux_pollenomics_lra.reconstruction import optimized
from bijux_pollenomics_lra.version import COMPATIBILITY_MODE


def _objective_inputs(layout: str = "C") -> list[np.ndarray]:
    kernels = np.array([[0.003, 1700.0, 0.09], [20.1, 0.000002, 1.3], [0.2, 0.7, 91.0]])
    if layout == "F":
        kernels = np.asfortranarray(kernels)
    elif layout == "strided":
        storage = np.zeros((6, 6))
        storage[::2, ::2] = kernels
        kernels = storage[::2, ::2]
    elif layout == "reversed":
        kernels = kernels[::-1, ::-1]
    return [
        np.array([0.01, 0.4, 1.7]),
        kernels,
        np.array([0.3, 0.0, 1.4]),
        np.array([0.17, 0.61, 0.22]),
        np.array([0.7, 2.2, 5.5]),
    ]


@pytest.mark.parametrize("layout", ["C", "F", "strided", "reversed"])
@pytest.mark.parametrize(
    "candidate",
    [np.array([0.2, 0.5, 0.3]), np.array([0.0, 1.0, 0.0]), np.zeros(3)],
)
def test_prepared_objective_preserves_exact_public_arithmetic_and_layouts(
    layout: str, candidate: np.ndarray
) -> None:
    inputs = _objective_inputs(layout)
    original = [value.copy() for value in inputs]
    expected = optimized.tf(candidate, *inputs)
    objective = optimized._prepare_objective(*inputs)
    actual = objective(candidate)
    if np.isnan(expected):
        assert np.isnan(actual)
    else:
        assert actual.hex() == expected.hex()
    for value, before in zip(inputs, original, strict=True):
        np.testing.assert_array_equal(value, before)


@pytest.mark.parametrize("layout", ["C", "F", "strided", "reversed"])
def test_prepared_objective_preserves_cancellation_sensitive_layouts(
    layout: str,
) -> None:
    inputs = _objective_inputs()
    kernels = np.array(
        [[1e16, 2.0, 3.0], [1.0, 4.0, 5.0], [-1e16, 6.0, 7.0]] * 5
        + [[0.13, 0.17, 0.19], [0.23, 0.29, 0.31]],
        order="F" if layout in ("F", "strided") else "C",
    )
    if layout == "strided":
        storage = np.zeros((34, 6), order="F")
        storage[::2, ::2] = kernels
        kernels = storage[::2, ::2]
    elif layout == "reversed":
        kernels = kernels[::-1, ::-1]
    inputs[1] = kernels
    inputs[2] = np.ones(17)
    for index in (0, 2, 3, 4):
        if layout == "strided":
            vector_storage = np.zeros(inputs[index].size * 2)
            vector_storage[::2] = inputs[index]
            inputs[index] = vector_storage[::2]
        elif layout == "reversed":
            inputs[index] = inputs[index][::-1]
    candidate = np.array([0.2, 0.5, 0.3])
    expected = optimized.tf(candidate, *inputs)
    actual = optimized._prepare_objective(*inputs)(candidate)
    assert actual.hex() == expected.hex()


def test_prepared_objective_owns_readonly_invariants(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    inputs = _objective_inputs("strided")
    candidate = np.array([0.2, 0.5, 0.3])
    expected = optimized.tf(candidate, *inputs)
    objective = optimized._prepare_objective(*inputs)
    original_forward = optimized._love_pollen_arrays
    original_distance = optimized.logeuclidean

    def forward(
        cover: np.ndarray,
        regional: np.ndarray,
        kernels: np.ndarray,
        fractions: np.ndarray,
        productivity: np.ndarray,
    ) -> np.ndarray:
        for owned, caller in zip(
            (regional, kernels, fractions, productivity),
            (inputs[0], inputs[1], inputs[2], inputs[4]),
            strict=True,
        ):
            assert not owned.flags.writeable
            assert not np.shares_memory(owned, caller)
        return original_forward(cover, regional, kernels, fractions, productivity)

    def distance(first: object, second: object) -> float:
        assert isinstance(second, np.ndarray)
        assert not second.flags.writeable
        assert not np.shares_memory(second, inputs[3])
        return original_distance(first, second)

    monkeypatch.setattr(optimized, "_love_pollen_arrays", forward)
    monkeypatch.setattr(optimized, "logeuclidean", distance)
    for value in inputs:
        value.fill(0)
    assert objective(candidate).hex() == expected.hex()
    assert objective(candidate).hex() == expected.hex()


@pytest.mark.parametrize("index", range(5))
def test_prepared_objective_refuses_masked_search_invariants(index: int) -> None:
    inputs = _objective_inputs()
    inputs[index] = np.ma.array(inputs[index], mask=True)
    with pytest.raises(ValidationError, match="masked"):
        optimized._prepare_objective(*inputs)
    with pytest.raises(ValidationError, match="masked"):
        optimized.tf(np.array([0.2, 0.5, 0.3]), *inputs)


@pytest.mark.parametrize("index", [0, 1, 2, 3])
def test_prepared_objective_preserves_nonfinite_source_intermediates(
    index: int,
) -> None:
    inputs = _objective_inputs()
    inputs[index].flat[0] = np.nan
    candidate = np.array([0.2, 0.5, 0.3])
    expected = optimized.tf(candidate, *inputs)
    actual = optimized._prepare_objective(*inputs)(candidate)
    assert np.isnan(expected)
    assert np.isnan(actual)


@pytest.mark.parametrize(
    "candidate",
    [
        np.array([-0.1, 0.5, 0.6]),
        np.array([np.nan, 0.5, 0.5]),
        np.array([np.inf, 0.5, 0.5]),
        np.array([0.5, 0.5]),
        np.array([[0.2, 0.5, 0.3]]),
        np.ma.array([0.2, 0.5, 0.3], mask=[True, False, False]),
    ],
)
def test_prepared_objective_keeps_candidate_refusals(candidate: np.ndarray) -> None:
    inputs = _objective_inputs()
    objective = optimized._prepare_objective(*inputs)
    with pytest.raises(ValidationError) as original:
        optimized.tf(candidate, *inputs)
    with pytest.raises(ValidationError) as prepared:
        objective(candidate)
    assert str(prepared.value) == str(original.value)


@pytest.mark.parametrize(
    ("index", "value"),
    [
        (0, np.array([0.1, 0.2])),
        (1, np.ones((2, 3))),
        (2, np.array([[0.3, 0.0, 1.4]])),
        (3, np.array([0.1, 0.2])),
        (4, np.array([0.7, 0.0, 5.5])),
    ],
)
def test_prepared_objective_refuses_invalid_invariant_dimensions_and_ppe(
    index: int, value: np.ndarray
) -> None:
    inputs = _objective_inputs()
    inputs[index] = value
    with pytest.raises(ValidationError) as original:
        optimized.tf(np.array([0.2, 0.5, 0.3]), *inputs)
    with pytest.raises(ValidationError) as prepared:
        optimized._prepare_objective(*inputs)
    assert str(prepared.value) == str(original.value)


def _inputs(
    fractions: list[float], *, taxa_count: int = 3
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    taxa = ["Alnus", "Betula", "Pinus"][:taxa_count]
    local = pd.DataFrame(
        {
            "coordinate": [1],
            **dict(zip(taxa, [[30], [50], [20]][:taxa_count], strict=True)),
        }
    )
    regional = pd.DataFrame(
        {
            "coordinate": [1],
            **dict(zip(taxa, [[60], [10], [30]][:taxa_count], strict=True)),
        }
    )
    params = pd.DataFrame(
        {
            "Taxon": taxa,
            "fallspeed": [0.024, 0.035, 0.06][:taxa_count],
            "ppe": [0.7, 2.2, 5.5][:taxa_count],
            "ppe.error": [0.0] * taxa_count,
        }
    )
    inner = np.array([10.0, 30.0, 100.0, 500.0])
    outer = np.array([30.0, 100.0, 500.0, 100000.0])
    area = np.pi * (outer**2 - inner**2)
    rings = pd.DataFrame(
        {
            "inner": inner,
            "outer": outer,
            "mean": (inner + outer) / 2,
            "ring": area,
            "terrestrial": area * fractions,
        }
    )
    return local, regional, params, rings


def _config(
    maximum: int,
    *,
    method: str = "optimized",
    optimized_profile: str = OptimizedLoveProfile.DISQOVER_SOURCE.value,
) -> LoveConfig:
    return LoveConfig(
        method=method,
        regional_basin_type="lake",
        regional_basin_diameter_m=300,
        local_basin_diameter_m=12,
        max_ring=maximum,
        repeats=1,
        stochastic=False,
        optimized_profile=optimized_profile,
    )


@pytest.mark.parametrize("fraction", [0.0, 0.5, 1.0])
def test_scientific_optimized_profile_accepts_bounded_terrestrial_area(
    fraction: float,
) -> None:
    result = run_love(
        *_inputs([1.0, fraction, 0.9, 0.6]),
        _config(1, optimized_profile=OptimizedLoveProfile.RING_TAXON_PRESERVING.value),
        regional_cover_draws=np.array([[0.89448, 0.04771, 0.05781]]),
        replay_candidates=np.array([[0.2, 0.5, 0.3]]),
    )
    assert result.auxiliary["terrestrial_fraction"].iloc[1] == pytest.approx(fraction)


@pytest.mark.parametrize("problem", ["land", "geometry", "tiny_geometry", "lost_land"])
def test_scientific_optimized_profile_rejects_inconsistent_area_before_optimization(
    problem: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    local, regional, params, rings = _inputs([1.0, 0.7, 0.9, 0.6])
    ring_values = rings["ring"].to_numpy(dtype=float).copy()
    if problem == "land":
        rings.loc[0, "terrestrial"] = np.nextafter(ring_values[0], np.inf)
    elif problem == "geometry":
        ring_values[0] *= 1.01
        rings["ring"] = ring_values
    elif problem == "tiny_geometry":
        rings.loc[0, ["inner", "outer", "mean"]] = [0.0, 1e-10, 5e-11]
        rings.loc[0, ["ring", "terrestrial"]] = [1e-9, 0.0]
    else:
        rings.loc[0, "terrestrial"] = np.nextafter(0.0, 1.0)

    def unexpected_optimizer(*args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("Invalid geometry reached the optimizer")

    monkeypatch.setattr(optimized, "optimize_box", unexpected_optimizer)
    with pytest.raises(
        ValidationError,
        match="(terrestrial area|circular annulus|terrestrial fraction)",
    ):
        run_love(
            local,
            regional,
            params,
            rings,
            _config(
                1, optimized_profile=OptimizedLoveProfile.RING_TAXON_PRESERVING.value
            ),
        )


@pytest.mark.parametrize("relative_offset,accepted", [(5e-9, True), (2e-8, False)])
def test_scientific_annulus_area_relative_tolerance(
    relative_offset: float, accepted: bool
) -> None:
    from bijux_pollenomics_lra.reconstruction.ring_geometry import (
        _validate_circular_areas,
    )

    inner, outer = np.array([1.0]), np.array([2.0])
    area = np.array([3 * np.pi * (1 + relative_offset)])
    if accepted:
        _validate_circular_areas(inner, outer, area, np.array([0.0]))
    else:
        with pytest.raises(ValidationError, match="circular annulus"):
            _validate_circular_areas(inner, outer, area, np.array([0.0]))


def test_scientific_annulus_area_handles_thin_and_unrepresentable_rings() -> None:
    from bijux_pollenomics_lra.reconstruction.ring_geometry import (
        _validate_circular_areas,
    )

    inner = np.array([1e8])
    outer = np.nextafter(inner, np.inf)
    area = np.pi * (outer - inner) * (outer + inner)
    _validate_circular_areas(inner, outer, area, np.array([0.0]))
    with (
        np.errstate(all="raise"),
        pytest.raises(ValidationError, match="circular annulus"),
    ):
        _validate_circular_areas(
            np.array([1e200]), np.array([2e200]), np.array([1e300]), np.array([0.0])
        )
    with pytest.raises(ValidationError, match="circular annulus"):
        _validate_circular_areas(
            np.array([0.0]), np.array([1e-200]), np.array([5e-324]), np.array([0.0])
        )


@pytest.mark.parametrize("kind", ["negative", "positive", "over_ring"])
def test_scientific_area_validation_preserves_source_precision(kind: str) -> None:
    local, regional, params, rings = _inputs([1.0, 0.7, 0.9, 0.6])
    land = rings["terrestrial"].to_numpy(dtype=object)
    with localcontext() as context:
        context.prec = 120
        area = Decimal.from_float(rings["ring"].to_numpy(dtype=float)[0])
        land[0] = {
            "negative": Decimal("-1e-400"),
            "positive": Decimal("1e-400"),
            "over_ring": area + Decimal("1e-80"),
        }[kind]
    rings["terrestrial"] = land
    with pytest.raises(ValidationError, match="terrestrial area"):
        run_love(
            local,
            regional,
            params,
            rings,
            _config(
                1, optimized_profile=OptimizedLoveProfile.RING_TAXON_PRESERVING.value
            ),
        )


def test_source_profile_retains_oversized_terrestrial_ratio() -> None:
    with pytest.warns(UserWarning, match="Terrestrial area exceeds"):
        result = run_love(
            *_inputs([0.0, 1.1, 0.9, 0.6]),
            _config(2),
            regional_cover_draws=np.array([[0.89448, 0.04771, 0.05781]]),
            replay_candidates=np.array([[0.2, 0.5, 0.3]]),
        )
    assert result.auxiliary["terrestrial_fraction"].iloc[1] == pytest.approx(1.1)


def _gpm_boundary_inputs(
    outer: float, land: float
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    local, regional, params, rings = _inputs([land, 0.7, 0.9, 0.6])
    rings.loc[0, "outer"] = outer
    rings.loc[0, "mean"] = (10 + outer) / 2
    rings.loc[0, "ring"] = np.pi * (outer**2 - 10**2)
    rings.loc[0, "terrestrial"] = np.pi * (outer**2 - 10**2) * land
    return local, regional, params, rings


@pytest.mark.parametrize("outer", [15.0, 20.0])
def test_scientific_optimized_refuses_negative_or_zero_supported_kernels(
    outer: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unexpected_optimizer(*args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("Unsupported deposition reached optimizer")

    monkeypatch.setattr(optimized, "optimize_box", unexpected_optimizer)
    config = replace(
        _config(1, optimized_profile=OptimizedLoveProfile.RING_TAXON_PRESERVING.value),
        distance_weighting="gpm neutral",
    )
    with pytest.raises(ValidationError) as raised:
        run_love(
            *_gpm_boundary_inputs(outer, 1.0),
            config,
            regional_cover_draws=[[0.3, 0.3, 0.4]],
        )
    assert raised.value.reason_code == "unsupported_optimized_deposition_support"


@pytest.mark.parametrize("invalid", [np.nan, np.inf, -1.0])
def test_scientific_optimized_refuses_nonfinite_or_negative_kernel_even_if_inactive(
    invalid: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    def invalid_kernels(radii: pd.DataFrame, params: object) -> pd.DataFrame:
        values = np.ones((len(radii), 3))
        values[0, 0] = invalid
        return pd.DataFrame(values)

    monkeypatch.setattr(optimized, "calK", invalid_kernels)
    config = _config(
        2, optimized_profile=OptimizedLoveProfile.RING_TAXON_PRESERVING.value
    )
    with pytest.raises(ValidationError) as raised:
        run_love(
            *_inputs([0.0, 0.7, 0.9, 0.6]),
            config,
            regional_cover_draws=[[0.3, 0.3, 0.4]],
        )
    assert raised.value.reason_code == "unsupported_optimized_deposition_support"


def test_scientific_optimized_allows_zero_kernel_on_inactive_ring() -> None:
    config = replace(
        _config(2, optimized_profile=OptimizedLoveProfile.RING_TAXON_PRESERVING.value),
        distance_weighting="gpm neutral",
    )
    result = run_love(
        *_gpm_boundary_inputs(20.0, 0.0),
        config,
        regional_cover_draws=[[0.3, 0.3, 0.4]],
        replay_candidates=np.array([[0.2, 0.5, 0.3]]),
    )
    assert (result.auxiliary["K"].iloc[0] == 0).all()
    np.testing.assert_allclose(result.cover["mean"].to_numpy()[-1], [0.2, 0.5, 0.3])


def test_scientific_optimized_refuses_lost_kernel_area_support(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def tiny_kernel(radii: pd.DataFrame, params: object) -> pd.DataFrame:
        values = np.ones((len(radii), 3))
        values[0, 0] = 1e-300
        return pd.DataFrame(values)

    monkeypatch.setattr(optimized, "calK", tiny_kernel)
    config = _config(
        1, optimized_profile=OptimizedLoveProfile.RING_TAXON_PRESERVING.value
    )
    with pytest.raises(
        ValidationError, match="kernel and terrestrial support underflow"
    ):
        run_love(
            *_inputs([1e-300, 0.7, 0.9, 0.6]),
            config,
            regional_cover_draws=[[0.3, 0.3, 0.4]],
        )


def test_scientific_optimized_refuses_lost_regional_deposition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def tiny_kernel(radii: pd.DataFrame, params: object) -> pd.DataFrame:
        values = np.ones((len(radii), 3))
        values[1, 0] = 1e-300
        return pd.DataFrame(values)

    monkeypatch.setattr(optimized, "calK", tiny_kernel)
    config = _config(
        1, optimized_profile=OptimizedLoveProfile.RING_TAXON_PRESERVING.value
    )
    with pytest.raises(ValidationError, match="inexact underflow"):
        run_love(
            *_inputs([1.0, 0.7, 0.9, 0.6]),
            config,
            regional_cover_draws=[[1e-300, 0.5, 0.5]],
        )


def test_source_optimized_keeps_negative_source_kernel() -> None:
    local, regional, params, rings = _gpm_boundary_inputs(15.0, 0.0)
    local = local[["coordinate", "Alnus"]]
    regional = regional[["coordinate", "Alnus"]]
    params = params.iloc[[0]]
    config = replace(_config(2), distance_weighting="gpm neutral")
    result = run_love(
        local,
        regional,
        params,
        rings,
        config,
        regional_cover_draws=[[1.0]],
        replay_candidates=np.array([[1.0]]),
    )
    assert result.auxiliary["K"].iloc[0, 0] < 0


@pytest.mark.parametrize(
    ("fractions", "maximum"),
    [([1.0, 0.7, 0.9, 0.6], 1), ([1.0, 0.7, 0.9, 0.6], 2), ([0.0, 0.7, 0.9, 0.6], 3)],
)
def test_source_dimension_drop_is_refused_before_optimizer(
    fractions: list[float], maximum: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unexpected_optimizer(*args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("Unsupported source dimensions reached the optimizer")

    monkeypatch.setattr(optimized, "optimize_box", unexpected_optimizer)
    with pytest.raises(ValidationError) as raised:
        run_love(*_inputs(fractions), _config(maximum))
    assert raised.value.reason_code == "unsupported_source_ring_dimensions"


def test_ring_taxon_profile_preserves_one_local_ring() -> None:
    result = run_love(
        *_inputs([1.0, 0.7, 0.9, 0.6]),
        _config(1, optimized_profile=OptimizedLoveProfile.RING_TAXON_PRESERVING.value),
        regional_cover_draws=np.array([[0.89448, 0.04771, 0.05781]]),
        replay_candidates=np.array([[0.2, 0.5, 0.3]]),
    )

    assert result.auxiliary["K"].shape == (4, 3)
    np.testing.assert_array_equal(result.cover["mean"].to_numpy(), [[0.2, 0.5, 0.3]])
    np.testing.assert_array_equal(
        result.pollen_percentages["mean"].to_numpy(), [[42.45, 18.19, 39.36]]
    )
    assert result.objective_values is not None
    np.testing.assert_allclose(
        result.objective_values.to_numpy(), [[1.2635232041994178]], atol=1e-13
    )
    assert result.manifest.algorithm == "LOVE-optimized-ring-taxon-preserving"
    assert result.manifest.compatibility_mode == "ring-taxon-preserving"
    assert (
        result.manifest.parameters["optimized_profile"]
        == OptimizedLoveProfile.RING_TAXON_PRESERVING.value
    )


def test_simplex_love_exports_a_closed_full_precision_cover() -> None:
    config = LoveConfig(
        method="optimized",
        regional_basin_type="lake",
        regional_basin_diameter_m=300,
        local_basin_diameter_m=12,
        max_ring=1,
        repeats=1,
        stochastic=False,
        optimized_profile="ring-taxon-preserving",
        optimizer_backend="scipy.slsqp-simplex-uniform",
        optimizer_iterations=300,
        optimizer_max_evaluations=16000,
        optimizer_tolerance=1e-8,
    )
    result = run_love(
        *_inputs([1.0, 0.7, 0.9, 0.6]),
        config,
        regional_cover_draws=np.array([[0.89448, 0.04771, 0.05781]]),
    )
    assert result.diagnostics[0].success
    assert result.cover["mean"].iloc[0].sum() == pytest.approx(1, abs=1e-12)
    assert result.manifest.parameters["optimizer_backend"] == config.optimizer_backend


@pytest.mark.parametrize(
    "profile,maximum,expected,fractions",
    [
        (
            OptimizedLoveProfile.DISQOVER_SOURCE.value,
            2,
            COMPATIBILITY_MODE,
            [0.0, 0.7, 0.9, 0.6],
        ),
        (
            OptimizedLoveProfile.RING_TAXON_PRESERVING.value,
            1,
            "ring-taxon-preserving",
            [1.0, 0.7, 0.9, 0.6],
        ),
    ],
)
def test_paired_and_series_manifests_name_the_actual_love_equations(
    profile: str,
    maximum: int,
    expected: str,
    fractions: list[float],
) -> None:
    local, regional, params, rings = _inputs(fractions)
    config = LRAConfig(
        RevealsConfig("lake", 300, iterations=1, stochastic=False),
        _config(maximum, optimized_profile=profile),
        seed=7,
    )
    candidates = np.array([[0.2, 0.5, 0.3]])
    paired = run_lra(
        local, regional, params, rings, config, replay_candidates=candidates
    )
    series = run_lra_series(
        local, regional, params, rings, config, replay_candidates=candidates
    )
    assert paired.local.manifest.compatibility_mode == expected
    assert paired.manifest.compatibility_mode == expected
    assert series.manifest.compatibility_mode == expected
    assert all(
        run.manifest.compatibility_mode == expected for run in series.runs.values()
    )


def test_ring_taxon_profile_preserves_one_regional_ring() -> None:
    result = run_love(
        *_inputs([1.0, 0.7, 0.9, 0.6]),
        _config(3, optimized_profile=OptimizedLoveProfile.RING_TAXON_PRESERVING.value),
        regional_cover_draws=np.array([[0.89448, 0.04771, 0.05781]]),
        replay_candidates=np.array([[0.2, 0.5, 0.3]]),
    )

    assert result.cover["mean"].shape == (3, 3)
    np.testing.assert_array_equal(
        result.pollen_percentages["mean"].to_numpy()[-1], [19.19, 29.7, 51.1]
    )
    assert result.objective_values is not None
    np.testing.assert_allclose(
        result.objective_values.to_numpy()[-1],
        np.array([1.160362808782417]),
        atol=1e-13,
    )


def test_source_optimized_love_samples_but_does_not_use_local_ppe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local, regional, params, rings = _inputs([0.0, 0.7, 0.9, 0.6])
    params["ppe.error"] = [0.07, 0.22, 0.55]
    nominal = params["ppe"].to_numpy(dtype=float)
    errors = params["ppe.error"].to_numpy(dtype=float)
    sampled: list[np.ndarray] = []

    def run_with_sample(draw: np.ndarray) -> LoveResult:
        def sample_local_ppe(
            n: int,
            mean: object,
            sds: object,
            *,
            rng: object,
        ) -> np.ndarray:
            assert n == len(nominal)
            assert rng is not None
            np.testing.assert_array_equal(mean, nominal)
            np.testing.assert_array_equal(sds, errors)
            sampled.append(draw.copy())
            return draw.copy()

        monkeypatch.setattr(optimized, "rnorm_reveals", sample_local_ppe)
        config = LoveConfig(
            method="optimized",
            regional_basin_type="lake",
            regional_basin_diameter_m=300,
            local_basin_diameter_m=12,
            max_ring=2,
            repeats=1,
            stochastic=True,
            seed=7,
        )
        return run_love(
            local,
            regional,
            params,
            rings,
            config,
            regional_cover_draws=np.array([[0.89448, 0.04771, 0.05781]]),
            local_count_draws=np.array([[30.0, 50.0, 20.0]]),
            replay_candidates=np.array([[0.2, 0.5, 0.3]]),
        )

    first = run_with_sample(np.array([0.1, 0.2, 0.3]))
    second = run_with_sample(np.array([7.0, 8.0, 9.0]))
    assert len(sampled) == 2
    assert not np.array_equal(sampled[0], sampled[1])
    pd.testing.assert_frame_equal(first.cover["mean"], second.cover["mean"])
    pd.testing.assert_frame_equal(
        first.pollen_percentages["mean"], second.pollen_percentages["mean"]
    )
    assert first.objective_values is not None
    assert second.objective_values is not None
    pd.testing.assert_frame_equal(first.objective_values, second.objective_values)
    assert np.isfinite(first.objective_values.to_numpy()).any()


@pytest.mark.parametrize("profile", ["unknown", "ring-taxon-preserving-other"])
def test_unknown_optimized_profile_is_refused(profile: str) -> None:
    with pytest.raises(ValidationError, match="optimized_profile"):
        _config(1, optimized_profile=profile)


def test_ring_taxon_profile_is_refused_for_analytical_love() -> None:
    with pytest.raises(ValidationError, match="requires optimized LOVE"):
        _config(
            1,
            method="analytical",
            optimized_profile=OptimizedLoveProfile.RING_TAXON_PRESERVING.value,
        )


@pytest.mark.parametrize("maximum", [2, 3])
def test_zero_land_dimension_cases_remain_supported(maximum: int) -> None:
    result = run_love(
        *_inputs([0.0, 0.7, 0.9, 0.0]),
        _config(maximum),
        replay_candidates=np.array([[0.2, 0.5, 0.3], [0.6, 0.1, 0.3]]),
    )
    assert result.cover["mean"].iloc[0].isna().all()
    assert np.isfinite(result.cover["mean"].iloc[1:].to_numpy()).all()
    assert len(result.diagnostics) == maximum - 1


def test_single_taxon_does_not_have_cross_taxon_recycling() -> None:
    result = run_love(
        *_inputs([1.0, 0.7, 0.9, 0.6], taxa_count=1),
        _config(1),
        replay_candidates=np.array([[1.0]]),
        regional_cover_draws=np.array([[1.0]]),
    )
    np.testing.assert_array_equal(result.cover["mean"].to_numpy(), [[1.0]])


def test_analytical_one_ring_does_not_use_ring_matrix_column_sums() -> None:
    result = run_love(*_inputs([1.0, 0.7, 0.9, 0.6]), _config(1, method="analytical"))
    assert np.isfinite(result.cover["mean"].to_numpy()).all()


@pytest.mark.parametrize("iterations", [1, 2])
def test_single_taxon_regional_source_wrapper_is_refused(iterations: int) -> None:
    _, regional, params, _ = _inputs([1.0, 0.7, 0.9, 0.6], taxa_count=1)
    with pytest.raises(ValidationError) as raised:
        run_reveals(
            regional,
            params,
            RevealsConfig(
                basin_type="lake",
                basin_diameter_m=300,
                iterations=iterations,
                stochastic=False,
            ),
        )
    assert raised.value.reason_code == "unsupported_source_taxon_dimensions"


@pytest.mark.parametrize("method", ["analytical", "optimized"])
def test_single_taxon_internal_regional_recomputation_is_refused(method: str) -> None:
    with pytest.raises(ValidationError) as raised:
        run_love(
            *_inputs([1.0, 0.7, 0.9, 0.6], taxa_count=1), _config(1, method=method)
        )
    assert raised.value.reason_code == "unsupported_source_taxon_dimensions"


def test_single_taxon_supplied_regional_analytical_path_remains_supported() -> None:
    result = run_love(
        *_inputs([1.0, 0.7, 0.9, 0.6], taxa_count=1),
        _config(1, method="analytical"),
        regional_cover_draws=np.array([[1.0]]),
    )
    np.testing.assert_allclose(result.cover["mean"].to_numpy(), [[1.0]], atol=1e-14)


@pytest.mark.parametrize(
    "profile,maximum,fractions",
    [
        (OptimizedLoveProfile.DISQOVER_SOURCE.value, 2, [0.0, 0.7, 0.9, 0.6]),
        (OptimizedLoveProfile.RING_TAXON_PRESERVING.value, 1, [1.0, 0.7, 0.9, 0.6]),
    ],
)
@pytest.mark.parametrize("unresolved", [True, False])
def test_supplied_local_draw_masks_preserve_profile_and_full_public_results(
    profile: str, maximum: int, fractions: list[float], unresolved: bool
) -> None:
    from dataclasses import replace

    inputs = _inputs(fractions)
    config = replace(_config(maximum, optimized_profile=profile), retain_samples=True)
    counts = np.array([[30.0, 50.0, 20.0]])
    regional = np.array([[0.89448, 0.04771, 0.05781]])
    candidates = np.array([[0.2, 0.5, 0.3]])
    expected = run_love(
        *inputs,
        config,
        local_count_draws=counts,
        regional_cover_draws=regional,
        replay_candidates=candidates,
    )
    masked = np.ma.array(counts, mask=[[unresolved, False, False]])
    if unresolved:
        with pytest.raises(ValidationError, match="local_count_draws contains masked"):
            run_love(
                *inputs,
                config,
                local_count_draws=masked,
                regional_cover_draws=regional,
                replay_candidates=candidates,
            )
        return
    actual = run_love(
        *inputs,
        config,
        local_count_draws=masked,
        regional_cover_draws=regional,
        replay_candidates=candidates,
    )
    assert actual.method == expected.method
    for name in ("cover", "pollen_percentages"):
        left, right = getattr(actual, name), getattr(expected, name)
        assert left.keys() == right.keys()
        for key in left:
            pd.testing.assert_frame_equal(left[key], right[key], check_exact=True)
    assert actual.objective_values is not None and expected.objective_values is not None
    assert actual.objective_values is not None and expected.objective_values is not None
    pd.testing.assert_frame_equal(
        actual.objective_values, expected.objective_values, check_exact=True
    )
    assert [d.as_dict() for d in actual.diagnostics] == [
        d.as_dict() for d in expected.diagnostics
    ]
    assert actual.samples.keys() == expected.samples.keys()
    for key in actual.samples:
        np.testing.assert_array_equal(actual.samples[key], expected.samples[key])
        assert actual.samples[key].tobytes() == expected.samples[key].tobytes()
    assert actual.auxiliary.keys() == expected.auxiliary.keys()
    for key in actual.auxiliary:
        if isinstance(actual.auxiliary[key], pd.DataFrame):
            pd.testing.assert_frame_equal(
                actual.auxiliary[key], expected.auxiliary[key], check_exact=True
            )
        else:
            np.testing.assert_array_equal(
                actual.auxiliary[key], expected.auxiliary[key]
            )
    assert actual.outlier is expected.outlier is None
    assert actual.outlier_quantile is expected.outlier_quantile is None
    assert (
        actual.manifest.scientific_identity() == expected.manifest.scientific_identity()
    )


@pytest.mark.parametrize(
    "profile,maximum,fractions",
    [
        (OptimizedLoveProfile.DISQOVER_SOURCE.value, 2, [0.0, 0.7, 0.9, 0.6]),
        (OptimizedLoveProfile.RING_TAXON_PRESERVING.value, 1, [1.0, 0.7, 0.9, 0.6]),
    ],
)
@pytest.mark.parametrize(
    "counts",
    [
        np.array([[30 + 9j, 50, 20]]),
        np.array([[30 + 9j, 50, 20]], dtype=object),
        [[True, 50, 20]],
    ],
)
def test_supplied_optimized_counts_refuse_nonreal_or_boolean_values(
    profile: str, maximum: int, fractions: list[float], counts: object
) -> None:
    with pytest.raises(ValidationError, match="local_count_draws"):
        run_love(
            *_inputs(fractions),
            _config(maximum, optimized_profile=profile),
            local_count_draws=counts,
            regional_cover_draws=np.array([[0.89448, 0.04771, 0.05781]]),
            replay_candidates=np.array([[0.2, 0.5, 0.3]]),
        )


@pytest.mark.parametrize("field", ["regional_cover_draws", "replay_candidates"])
@pytest.mark.parametrize("kind", ["complex", "boolean"])
@pytest.mark.parametrize(
    "profile,maximum,fractions",
    [
        (OptimizedLoveProfile.DISQOVER_SOURCE.value, 2, [0.0, 0.7, 0.9, 0.6]),
        (OptimizedLoveProfile.RING_TAXON_PRESERVING.value, 1, [1.0, 0.7, 0.9, 0.6]),
    ],
)
def test_supplied_optimized_vectors_refuse_nonreal_or_boolean(
    field: str, kind: str, profile: str, maximum: int, fractions: list[float]
) -> None:
    supplied: dict[str, Any] = {
        "regional_cover_draws": np.array([[0.89448, 0.04771, 0.05781]]),
        "replay_candidates": np.array([[0.2, 0.5, 0.3]]),
        "local_count_draws": np.array([[30.0, 50.0, 20.0]]),
    }
    if kind == "complex":
        supplied[field] = supplied[field].astype(complex)
        supplied[field][0, 0] += 2j
    else:
        supplied[field] = [[True, 0.0, 0.0]]
    with pytest.raises(ValidationError):
        run_love(
            *_inputs(fractions), _config(maximum, optimized_profile=profile), **supplied
        )


@pytest.mark.parametrize("field", ["mKlocal", "vSampleLocPro"])
@pytest.mark.parametrize("prepared", [False, True])
def test_objective_refuses_complex_measurements(field: str, prepared: bool) -> None:
    regional, kernels, fractions, observed, ppe = _objective_inputs()
    if field == "mKlocal":
        kernels = kernels.astype(complex)
        kernels[0, 0] += 2j
    else:
        observed = observed.astype(complex)
        observed[0] += 2j
    with pytest.raises(ValidationError, match=field):
        if prepared:
            optimized._prepare_objective(regional, kernels, fractions, observed, ppe)
        else:
            optimized.tf([0.2, 0.5, 0.3], regional, kernels, fractions, observed, ppe)


def test_fractional_count_draws_keep_real_results() -> None:
    kwargs: dict[str, Any] = {
        "regional_cover_draws": np.array([[0.89448, 0.04771, 0.05781]]),
        "replay_candidates": np.array([[0.2, 0.5, 0.3]]),
    }
    inputs = _inputs([0.0, 0.7, 0.9, 0.6])
    expected = run_love(
        *inputs, _config(2), local_count_draws=np.array([[30.5, 50, 20]]), **kwargs
    )
    actual = run_love(*inputs, _config(2), local_count_draws=[[30.5, 50, 20]], **kwargs)
    pd.testing.assert_frame_equal(
        actual.cover["mean"], expected.cover["mean"], check_exact=True
    )
    assert actual.objective_values is not None and expected.objective_values is not None
    pd.testing.assert_frame_equal(
        actual.objective_values, expected.objective_values, check_exact=True
    )


def test_nonfinite_optimized_counts_remain_refused() -> None:
    with pytest.raises(ValidationError, match="local counts"):
        run_love(
            *_inputs([0.0, 0.7, 0.9, 0.6]),
            _config(2),
            local_count_draws=[[float("nan"), 50, 20]],
            regional_cover_draws=[[0.89448, 0.04771, 0.05781]],
            replay_candidates=[[0.2, 0.5, 0.3]],
        )


@pytest.mark.parametrize("candidates", [np.array([[0.2 + 3j, 0.8]]), [[True, 0.5]]])
def test_replay_optimizer_refuses_nonreal_or_boolean_candidates(
    candidates: Any,
) -> None:
    from bijux_pollenomics_lra.optimization.solver import ReplayOptimizer

    with pytest.raises(ValidationError, match="replay_candidates"):
        ReplayOptimizer(candidates)


def test_optimized_refuses_lost_supplied_local_count_support() -> None:
    with pytest.raises(ValidationError, match="rounded to zero"):
        run_love(
            *_inputs([0.0, 0.7, 0.9, 0.6]),
            _config(2),
            local_count_draws=[["-1e-400", 50, 20]],
            regional_cover_draws=[[0.89448, 0.04771, 0.05781]],
            replay_candidates=[[0.2, 0.5, 0.3]],
        )
