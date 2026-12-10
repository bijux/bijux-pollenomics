"""Counterexamples found while adopting the supplied reference implementation."""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from fractions import Fraction
from typing import Any, cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    LoveConfig,
    LRAConfig,
    RevealsConfig,
    ValidationError,
    run_love,
    run_lra_series,
    run_reveals,
)
from bijux_pollenomics_lra.models.validation import (
    finite_number,
    integer,
    normalise_parameters,
)
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.resources.examples import load_love_example


def _config() -> LRAConfig:
    return LRAConfig(
        RevealsConfig("lake", 300, iterations=2, stochastic=False),
        LoveConfig("analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False),
        seed=9,
    )


@pytest.mark.parametrize("method", ["analytical", "optimized"])
@pytest.mark.parametrize(
    "boundary",
    [
        Fraction(1) - Fraction(1, 2**55),
        Decimal("0.9999999999999999722444243843710864894092082977294921875"),
        "0.9999999999999999722444243843710864894092082977294921875",
    ],
)
def test_love_refuses_exact_source_ring_overlap_lost_to_float(
    boundary: Any, method: str
) -> None:
    local, regional, params, rings = load_love_example()
    rings["inner"] = rings["inner"].astype(object)
    rings.iat[1, list(rings.columns).index("inner")] = boundary
    config = LoveConfig(method, "lake", 300, 12.9, 10, repeats=2, stochastic=False)
    with pytest.raises(ValidationError, match="overlap"):
        run_love(local, regional, params["ppes"], rings, config)


@pytest.mark.parametrize(
    "column,row,value,message",
    [
        ("inner", 0, Decimal("-1e-400"), "inner"),
        ("mean", 1, Decimal("0.99999999999999999"), "mean"),
    ],
)
def test_love_refuses_source_radius_outside_exact_boundary(
    column: str, row: int, value: Any, message: str
) -> None:
    local, regional, params, rings = load_love_example()
    rings[column] = rings[column].astype(object)
    rings.iat[row, list(rings.columns).index(column)] = value
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False
    )
    with pytest.raises(ValidationError, match=message):
        run_love(local, regional, params["ppes"], rings, config)


def test_love_refuses_nested_overlap_before_opaque_conversion() -> None:
    local, regional, params, rings = load_love_example()
    nested = np.array(Fraction(1) - Fraction(1, 2**55), dtype=object)
    rings["inner"] = rings["inner"].astype(object)
    rings.iat[1, list(rings.columns).index("inner")] = cast(Any, nested)
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False
    )
    with pytest.raises(ValidationError, match="overlap"):
        run_love(local, regional, params["ppes"], rings, config)


def test_love_refuses_untrusted_fraction_subclass_radius() -> None:
    class CustomFraction(Fraction):
        pass

    local, regional, params, rings = load_love_example()
    rings["inner"] = rings["inner"].astype(object)
    rings.iat[1, list(rings.columns).index("inner")] = cast(Any, CustomFraction(1))
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False
    )
    with pytest.raises(ValidationError, match="supported exact numeric"):
        run_love(local, regional, params["ppes"], rings, config)


def test_love_refuses_opaque_radius_before_conversion_can_mutate_other_radius() -> None:
    nested = np.array(Fraction(1), dtype=object)

    class Mutator:
        calls = 0

        def __float__(self) -> float:
            self.calls += 1
            nested[()] = Fraction(1) - Fraction(1, 2**55)
            return 0.0

    local, regional, params, rings = load_love_example()
    rings["inner"] = rings["inner"].astype(object)
    mutator = Mutator()
    rings.iat[0, list(rings.columns).index("inner")] = cast(Any, mutator)
    rings.iat[1, list(rings.columns).index("inner")] = cast(Any, nested)
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False
    )
    with pytest.raises(ValidationError, match="supported exact numeric"):
        run_love(local, regional, params["ppes"], rings, config)
    assert mutator.calls == 0
    assert nested.item() == 1


def test_love_does_not_assume_decimal_and_binary_boundary_are_identical() -> None:
    local, regional, params, rings = load_love_example()
    rings["inner"] = rings["inner"].astype(object)
    rings.iat[0, list(rings.columns).index("outer")] = 0.1
    rings.iat[0, list(rings.columns).index("mean")] = 0.05
    rings.iat[1, list(rings.columns).index("inner")] = cast(Any, Decimal("0.1"))
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False
    )
    with pytest.raises(ValidationError, match="overlap"):
        run_love(local, regional, params["ppes"], rings, config)


def test_love_refuses_excessive_exact_radius_precision() -> None:
    local, regional, params, rings = load_love_example()
    rings["inner"] = rings["inner"].astype(object)
    rings.iat[0, list(rings.columns).index("inner")] = cast(
        Any, Decimal("1e-999999999")
    )
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False
    )
    with pytest.raises(ValidationError, match="precision exceeds"):
        run_love(local, regional, params["ppes"], rings, config)


def test_love_refuses_non_ascii_radius_as_validation_error() -> None:
    local, regional, params, rings = load_love_example()
    rings["inner"] = rings["inner"].astype(object)
    rings.iat[0, list(rings.columns).index("inner")] = b"\xff"
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False
    )
    with pytest.raises(ValidationError, match="radii"):
        run_love(local, regional, params["ppes"], rings, config)


def test_love_refuses_extended_precision_overlap_when_supported() -> None:
    if np.finfo(np.longdouble).eps >= np.finfo(np.float64).eps:
        pytest.skip("extended floating point has no additional precision")
    local, regional, params, rings = load_love_example()
    rings["inner"] = rings["inner"].astype(object)
    rings.iat[1, list(rings.columns).index("inner")] = cast(
        Any, np.longdouble(1) - np.finfo(np.longdouble).eps / 2
    )
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False
    )
    with pytest.raises(ValidationError, match="overlap"):
        run_love(local, regional, params["ppes"], rings, config)


def test_optimized_love_refuses_nonfinite_total_of_finite_local_counts() -> None:
    local, regional, params, rings = load_love_example()
    local.iloc[:, 1:] = 1e308
    config = LoveConfig("optimized", "lake", 300, 12.9, 10, repeats=2, stochastic=False)
    with pytest.raises(ValidationError, match="total.*finite"):
        run_love(local, regional, params["ppes"], rings, config)


def test_analytical_love_keeps_finite_scaled_results_when_count_sum_overflows() -> None:
    local, regional, params, rings = load_love_example()
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False
    )
    local.iloc[:, 1:] = 1.0
    expected = run_love(local, regional, params["ppes"], rings, config)
    local.iloc[:, 1:] = 1e308
    with np.errstate(over="ignore", invalid="ignore"):
        actual = run_love(local, regional, params["ppes"], rings, config)
    np.testing.assert_allclose(
        actual.cover["mean"].to_numpy(),
        expected.cover["mean"].to_numpy(),
        rtol=1e-12,
        atol=1e-12,
        equal_nan=True,
    )


def test_optimized_love_refuses_nonfinite_total_of_supplied_counts() -> None:
    local, regional, params, rings = load_love_example()
    config = LoveConfig("optimized", "lake", 300, 12.9, 10, repeats=2, stochastic=False)
    draws = np.full((2, len(local.columns) - 1), 1e308)
    with pytest.raises(ValidationError, match="draw total.*finite"):
        run_love(
            local, regional, params["ppes"], rings, config, local_count_draws=draws
        )


def test_series_refuses_distinct_fractional_coordinates_that_round_together() -> None:
    local, regional, params, rings = load_love_example()
    local[local.columns[0]] = pd.Series(
        [Fraction(1, 3)], index=local.index, dtype=object
    )
    regional[regional.columns[0]] = pd.Series(
        [Fraction(1, 3) + Fraction(1, 10**30)], index=regional.index, dtype=object
    )
    with pytest.raises(ValidationError, match="coordinates do not match"):
        run_lra_series(local, regional, params["ppes"], rings, _config())


def test_series_reports_mismatch_for_fraction_with_very_large_denominator() -> None:
    local, regional, params, rings = load_love_example()
    local[local.columns[0]] = pd.Series(
        [Fraction(1, 10**5000)], index=local.index, dtype=object
    )
    regional[regional.columns[0]] = pd.Series(
        [Fraction(1, 10**5001)], index=regional.index, dtype=object
    )
    with pytest.raises(ValidationError, match="coordinates do not match"):
        run_lra_series(local, regional, params["ppes"], rings, _config())


def test_matching_fractional_coordinates_reach_existing_reconstruction_admission() -> (
    None
):
    local, regional, params, rings = load_love_example()
    for table in (local, regional):
        table[table.columns[0]] = pd.Series(
            [Fraction(1, 3)], index=table.index, dtype=object
        )
    with pytest.raises(
        ValidationError, match="pollen must contain only numeric values"
    ):
        run_lra_series(local, regional, params["ppes"], rings, _config())


def test_series_rejects_coordinate_with_custom_identity_behavior() -> None:
    class MisleadingFloat(float):
        def __eq__(self, other: object) -> bool:
            return True

    local, regional, params, rings = load_love_example()
    local[local.columns[0]] = pd.Series(
        [MisleadingFloat(100)], index=local.index, dtype=object
    )
    with pytest.raises(ValidationError, match="coordinate identity is unsupported"):
        run_lra_series(local, regional, params["ppes"], rings, _config())


def test_series_rejects_extended_precision_coordinate_outside_binary64() -> None:
    if np.finfo(np.longdouble).max <= np.finfo(np.float64).max:
        pytest.skip("extended floating point has no larger range on this platform")
    local, regional, params, rings = load_love_example()
    local[local.columns[0]] = pd.Series(
        [np.finfo(np.longdouble).max], index=local.index, dtype=object
    )
    with pytest.raises(ValidationError, match="finite"):
        run_lra_series(local, regional, params["ppes"], rings, _config())


def test_series_preserves_adjacent_float_keys_and_duplicate_frame_indexes() -> None:
    local, regional, params, rings = load_love_example()
    coordinates = np.array([100.0, np.nextafter(100.0, np.inf)])
    local = pd.concat([local, local])
    regional = pd.concat([regional, regional])
    local.iloc[:, 0] = coordinates
    regional.iloc[:, 0] = coordinates[::-1]
    result = run_lra_series(local, regional, params["ppes"], rings, _config())
    assert len(result.runs) == 2
    assert [float(key) for key in result.runs] == coordinates.tolist()


@pytest.mark.parametrize(
    "coordinates",
    [[2**53, 2**53 + 1], [2**53 + 1], [-(2**53 + 1)]],
)
def test_series_refuses_integer_identity_loss_before_reconstruction(
    coordinates: list[int], monkeypatch: pytest.MonkeyPatch
) -> None:
    local, regional, params, rings = load_love_example()
    local = pd.concat([local] * len(coordinates), ignore_index=True)
    regional = pd.concat([regional] * len(coordinates), ignore_index=True)
    local[local.columns[0]] = coordinates
    regional[regional.columns[0]] = coordinates[::-1]
    original_local = local.copy(deep=True)
    original_regional = regional.copy(deep=True)

    def unexpected_reconstruction(*args: object, **kwargs: object) -> None:
        pytest.fail("Precision loss must be refused before model execution")

    monkeypatch.setattr(
        "bijux_pollenomics_lra.workflows.series.run_lra", unexpected_reconstruction
    )
    with pytest.raises(ValidationError) as caught:
        run_lra_series(local, regional, params["ppes"], rings, _config())
    assert caught.value.reason_code == "coordinate_precision_loss"
    pd.testing.assert_frame_equal(local, original_local)
    pd.testing.assert_frame_equal(regional, original_regional)


@pytest.mark.parametrize(
    "coordinates,reason",
    [
        ([2**53 + 1, 1.5], "coordinate_precision_loss"),
        ([1.5, -(2**53 + 1)], "coordinate_precision_loss"),
        (["100", "200"], "invalid_coordinate_type"),
        ([True, 1.5], "invalid_coordinate_type"),
    ],
)
def test_series_validates_original_object_scalars_before_coercion(
    coordinates: list[object], reason: str
) -> None:
    local, regional, params, rings = load_love_example()
    local = pd.concat([local, local], ignore_index=True)
    regional = pd.concat([regional, regional], ignore_index=True)
    local[local.columns[0]] = pd.Series(coordinates, dtype=object)
    regional[regional.columns[0]] = pd.Series(coordinates[::-1], dtype=object)
    with pytest.raises(ValidationError) as caught:
        run_lra_series(local, regional, params["ppes"], rings, _config())
    assert caught.value.reason_code == reason


def test_series_retains_exact_large_integer_coordinates() -> None:
    local, regional, params, rings = load_love_example()
    coordinates = [2**53, 2**53 + 2]
    local = pd.concat([local, local], ignore_index=True)
    regional = pd.concat([regional, regional], ignore_index=True)
    local[local.columns[0]] = coordinates
    regional[regional.columns[0]] = coordinates[::-1]
    result = run_lra_series(local, regional, params["ppes"], rings, _config())
    assert len(result.runs) == 2
    assert [int(key) for key in result.runs] == coordinates


@pytest.mark.parametrize("invalid", [np.nan, np.inf, -np.inf])
def test_series_rejects_nonfinite_pairing_coordinates(invalid: float) -> None:
    local, regional, params, rings = load_love_example()
    local.iloc[0, 0] = invalid
    regional.iloc[0, 0] = invalid
    with pytest.raises(ValidationError, match="finite"):
        run_lra_series(local, regional, params["ppes"], rings, _config())


def test_supplied_reveals_draws_are_part_of_provenance() -> None:
    _, regional, params, _ = load_love_example()
    draws = np.tile(params["ppes"]["ppe"].to_numpy(dtype=float), (1, 2, 1))
    result = run_reveals(regional, params["ppes"], _config().reveals, ppe_draws=draws)
    assert result.manifest.inputs["ppe_draws"] == sha256_object(draws)
    assert result.manifest.runtime["numerical_backend"] == "python-numpy-scipy"


def test_optimized_love_refuses_unused_supplied_ppe_draws() -> None:
    local, regional, params, rings = load_love_example()
    config = LoveConfig("optimized", "lake", 300, 12.9, 10, repeats=2, stochastic=False)
    with pytest.raises(ValidationError, match="does not consume local_ppe_draws"):
        run_love(
            local,
            regional,
            params["ppes"],
            rings,
            config,
            local_ppe_draws=np.ones((2, 10)),
        )


def test_parameter_normalization_cannot_create_ambiguous_columns() -> None:
    _, _, params, _ = load_love_example()
    table = params["ppes"].copy()
    table[" ppe "] = table["ppe"]
    with pytest.raises(ValidationError, match="duplicate normalized"):
        normalise_parameters(table)


def test_parent_identity_is_stable_across_execution_timestamps() -> None:
    from bijux_pollenomics_lra.api import run_lra

    local, regional, params, rings = load_love_example()
    first = run_lra(local, regional, params["ppes"], rings, _config())
    second = run_lra(local, regional, params["ppes"], rings, _config())
    assert first.manifest.generated_at_utc != second.manifest.generated_at_utc
    assert first.manifest.scientific_identity() == second.manifest.scientific_identity()


def test_failed_optimizer_is_refused_with_diagnostics() -> None:
    from bijux_pollenomics_lra.api import ConvergenceError

    local, regional, params, rings = load_love_example()
    config = LoveConfig(
        "optimized",
        "lake",
        300,
        12.9,
        10,
        repeats=1,
        stochastic=False,
        optimizer_max_evaluations=1,
    )
    with pytest.raises(ConvergenceError) as error:
        run_love(local, regional, params["ppes"], rings, config)
    assert error.value.reason_code == "optimizer_nonconvergence"
    assert error.value.diagnostics
    assert all(not result["success"] for result in error.value.diagnostics)


def test_public_love_does_not_guess_percentage_draw_units() -> None:
    local, regional, params, rings = load_love_example()
    with pytest.raises(ValidationError, match="fractions, not percentages"):
        run_love(
            local,
            regional,
            params["ppes"],
            rings,
            _config().love,
            regional_cover_draws=np.full((2, 10), 10.0),
        )


@pytest.mark.parametrize("method", ["analytical", "optimized"])
def test_wholly_unsupported_local_geometry_is_refused(method: str) -> None:
    local, regional, params, rings = load_love_example()
    config = LoveConfig(method, "lake", 300, 12.9, 2, repeats=1, stochastic=False)
    with pytest.raises(ValidationError) as error:
        run_love(local, regional, params["ppes"], rings, config)
    assert error.value.reason_code == "no_valid_local_rings"


@pytest.mark.parametrize(
    "column,value,reason",
    [
        ("inner", 0.5, "overlapping_rings"),
        ("mean", 5.0, "invalid_ring_mean"),
    ],
)
def test_invalid_ring_support_cannot_double_count_or_mislabel_geometry(
    column: str,
    value: float,
    reason: str,
) -> None:
    local, regional, params, rings = load_love_example()
    position = rings.columns.get_loc(column)
    assert isinstance(position, int)
    rings.iat[1, position] = value
    with pytest.raises(ValidationError) as error:
        run_love(local, regional, params["ppes"], rings, _config().love)
    assert error.value.reason_code == reason


def test_fractional_regional_diameter_is_rejected_not_truncated() -> None:
    with pytest.raises(ValidationError, match="integer"):
        diameter: object = 300.5
        dynamic_config: Callable[..., LoveConfig] = LoveConfig
        dynamic_config("analytical", "lake", diameter, 12.9, 10)


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        np.bool_(True),
        np.bool_(False),
        np.array(True),
        [False],
        np.array([True], dtype=object),
    ],
)
def test_finite_physical_scalar_refuses_boolean_source_layouts(value: object) -> None:
    with pytest.raises(ValidationError, match="excluding booleans"):
        finite_number(value, "physical scalar")


@pytest.mark.parametrize("field", ["local_basin_diameter_m", "optimizer_tolerance"])
@pytest.mark.parametrize("value", [True, False, np.bool_(True), np.array(False)])
def test_love_configuration_cannot_turn_flags_into_geometry_or_tolerance(
    field: str, value: object
) -> None:
    config: Callable[..., LoveConfig] = LoveConfig
    settings: dict[str, object] = {
        "method": "analytical",
        "regional_basin_type": "lake",
        "regional_basin_diameter_m": 300,
        "local_basin_diameter_m": 12.9,
        "max_ring": 10,
        field: value,
    }
    with pytest.raises(ValidationError, match="excluding booleans"):
        config(**settings)


@pytest.mark.parametrize("sign", [-1, 1])
def test_unrepresentable_scalar_has_public_finite_value_refusal(sign: int) -> None:
    with pytest.raises(ValidationError, match="finite number") as error:
        finite_number(sign * 10**1000, "physical scalar")
    assert isinstance(error.value.__cause__, OverflowError)
    config: Callable[..., LoveConfig] = LoveConfig
    with pytest.raises(ValidationError, match="finite number"):
        config("analytical", "lake", 300, sign * 10**1000, 10)


@pytest.mark.parametrize("sign", [-1, 1])
def test_unrepresentable_integer_has_public_integer_refusal(sign: int) -> None:
    with pytest.raises(ValidationError, match="must be an integer"):
        integer(sign * 10**1000, "repeats")
    config: Callable[..., LoveConfig] = LoveConfig
    with pytest.raises(ValidationError, match="must be an integer"):
        config("analytical", "lake", 300, 12.9, 10, repeats=sign * 10**1000)


def test_object_scalar_containers_preserve_public_numerical_admission() -> None:
    with pytest.raises(ValidationError, match="finite number"):
        finite_number([10**1000], "physical scalar")
    with pytest.raises(ValidationError, match="must be an integer"):
        integer([10**1000], "repeats")
    boolean = np.array([True], dtype=object)
    with pytest.raises(ValidationError, match="must be an integer"):
        integer(boolean, "repeats")
    assert integer(np.array([2], dtype=object), "repeats") == 2
    config: Callable[..., LoveConfig] = LoveConfig
    with pytest.raises(ValidationError, match="finite number"):
        config("analytical", "lake", 300, [10**1000], 10)
    with pytest.raises(ValidationError, match="excluding booleans"):
        config("analytical", "lake", 300, boolean, 10)
    admitted = config("analytical", "lake", 300, np.array([2.5], dtype=object), 10)
    assert admitted.local_basin_diameter_m == 2.5


@pytest.mark.parametrize(
    "value,expected",
    [
        (0, 0.0),
        (1, 1.0),
        (np.int64(3), 3.0),
        (np.float64(2.5), 2.5),
        (np.array(2.5), 2.5),
        (np.array([2.5], dtype=object), 2.5),
        ([2.5], 2.5),
        ((2.5,), 2.5),
        (pd.Series([2.5]), 2.5),
    ],
)
def test_finite_scalar_preserves_numerical_values_and_singleton_layouts(
    value: object, expected: float
) -> None:
    assert finite_number(value, "physical scalar", minimum=0, maximum=3) == expected


def test_love_scalar_boundaries_remain_numerical_and_explicit() -> None:
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        np.nextafter(0.0, 1.0),
        10,
        optimizer_tolerance=0.0,
    )
    assert config.local_basin_diameter_m == np.nextafter(0.0, 1.0)
    assert config.optimizer_tolerance == 0.0
    with pytest.raises(ValidationError, match="must be >"):
        LoveConfig("analytical", "lake", 300, 0.0, 10)
    with pytest.raises(ValidationError, match="must be >="):
        LoveConfig("analytical", "lake", 300, 12.9, 10, optimizer_tolerance=-1.0)
