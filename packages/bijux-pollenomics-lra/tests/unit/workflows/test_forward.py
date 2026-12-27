"""Target-specific geometry and outcome-free preparation boundaries."""

from __future__ import annotations

from dataclasses import fields
from fractions import Fraction
import inspect
from typing import Any, cast
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    ForwardConfig,
    ValidationError,
    forward_deposition,
    prepare_forward_inputs,
)


def _inputs(radius: float = 10) -> tuple[pd.DataFrame, pd.DataFrame]:
    params = pd.DataFrame(
        {
            "Taxon": ["Alnus", "Betula", "Pinus"],
            "fallspeed": [0.024, 0.035, 0.06],
            "ppe": [0.7, 2.2, 5.5],
            "ppe.error": [0.0, 0.0, 0.0],
        }
    )
    edges = np.array([radius, 3 * radius, 10 * radius, 50 * radius, 100000.0])
    area = np.pi * np.diff(edges**2)
    return params, pd.DataFrame(
        {
            "inner": edges[:-1],
            "outer": edges[1:],
            "mean": (edges[:-1] + edges[1:]) / 2,
            "ring": area,
            "terrestrial": area * np.array([1.0, 0.7, 0.9, 0.6]),
        }
    )


@pytest.mark.parametrize("direction", [-1, 1])
def test_forward_refuses_fractional_overlap_or_gap_lost_to_float(
    direction: int,
) -> None:
    params, rings = _inputs()
    rings["inner"] = rings["inner"].astype(object)
    rings.iloc[1, 0] = cast(Any, Fraction(30) + direction * Fraction(1, 2**50))
    with pytest.raises(ValidationError):
        prepare_forward_inputs(params, rings, [0.6, 0.1, 0.3], ForwardConfig(2, 20))


def test_forward_refuses_fractional_shore_offset_lost_to_float() -> None:
    params, rings = _inputs()
    rings["inner"] = rings["inner"].astype(object)
    rings.iloc[0, 0] = cast(Any, Fraction(10) - Fraction(1, 2**52))
    with pytest.raises(ValidationError):
        prepare_forward_inputs(params, rings, [0.6, 0.1, 0.3], ForwardConfig(2, 20))


@pytest.mark.parametrize("count", [1, 2, 3])
def test_target_geometry_and_single_ring_axes(count: int) -> None:
    predictions = []
    for radius in [10.0, 40.0]:
        prepared = prepare_forward_inputs(
            *_inputs(radius), [0.6, 0.1, 0.3], ForwardConfig(count, 2 * radius)
        )
        result = forward_deposition(
            [0.2, 0.5, 0.3],
            prepared.regional_deposition,
            prepared.local_k,
            prepared.terrestrial_fraction,
            prepared.ppe,
        )
        assert prepared.local_k.shape == (count, 3)
        assert prepared.regional_deposition.shape == (3,)
        assert prepared.taxa == ("Alnus", "Betula", "Pinus")
        assert result.pollen_fraction.sum() == pytest.approx(1.0)
        assert prepared.method_profile == result.method_profile
        assert (
            prepared.preparation_profile
            == "disqover-0.9.14-corrected-matrix-homogeneous-v1"
        )
        predictions.append(result.pollen_fraction)
    assert not np.allclose(predictions[0], predictions[1])
    assert set(inspect.signature(prepare_forward_inputs).parameters) == {
        "params",
        "rings",
        "regional_cover",
        "config",
    }


def test_independent_immutable_arrays_and_no_random_state_use() -> None:
    params, rings = _inputs()
    cover = np.array([0.6, 0.1, 0.3])
    np.random.seed(17)
    expected = np.random.random(3)
    np.random.seed(17)
    prepared = prepare_forward_inputs(params, rings, cover, ForwardConfig(2, 20))
    np.testing.assert_array_equal(np.random.random(3), expected)
    before = prepared.ppe.copy()
    params.loc[:, "ppe"] = 100
    rings.loc[:, "terrestrial"] = 0
    cover[:] = 0
    np.testing.assert_array_equal(prepared.ppe, before)
    np.testing.assert_array_equal(prepared.regional_cover, [0.6, 0.1, 0.3])
    for array in [
        prepared.local_k,
        prepared.ppe,
        prepared.regional_cover,
        prepared.regional_deposition,
    ]:
        with pytest.raises(ValueError):
            array.setflags(write=True)


def test_rounded_regional_fractions_are_explicit_and_not_normalized() -> None:
    cover = np.array([0.33333, 0.33333, 0.33333])
    with pytest.raises(ValidationError):
        prepare_forward_inputs(*_inputs(), cover, ForwardConfig(2, 20))
    prepared = prepare_forward_inputs(
        *_inputs(),
        cover,
        ForwardConfig(2, 20, regional_cover_profile="disqover-rounded-fractions"),
    )
    np.testing.assert_array_equal(prepared.regional_cover, cover)
    assert prepared.regional_cover.sum() != 1.0


@pytest.mark.parametrize(
    "failure",
    [
        "overlap",
        "gap",
        "shore",
        "mean",
        "area",
        "land",
        "zero_local",
        "regional_absent",
        "cutoff",
        "nonfinite",
    ],
)
def test_invalid_geometry_refused(failure: str) -> None:
    params, rings = _inputs()
    config = ForwardConfig(2, 20)
    if failure == "overlap":
        rings.loc[1, "inner"] = 20
    elif failure == "gap":
        rings.loc[1, "inner"] = 40
    elif failure == "shore":
        config = ForwardConfig(2, 80)
    elif failure == "mean":
        rings.loc[0, "mean"] = 200
    elif failure == "area":
        rings.loc[0, "ring"] = 1
    elif failure == "land":
        rings.loc[0, "terrestrial"] = 2 * rings["ring"].to_numpy(dtype=float)[0]
    elif failure == "zero_local":
        rings.loc[:1, "terrestrial"] = 0
    elif failure == "regional_absent":
        config = ForwardConfig(4, 20)
    elif failure == "cutoff":
        rings.loc[3, "outer"] = 100001
    elif failure == "nonfinite":
        rings.loc[0, "inner"] = np.nan
    with pytest.raises(ValidationError):
        prepare_forward_inputs(params, rings, [0.6, 0.1, 0.3], config)


@pytest.mark.parametrize(
    "failure", ["duplicate", "blank", "zero_ppe", "speed", "sd", "boolean", "string"]
)
def test_invalid_parameters_refused(failure: str) -> None:
    params, rings = _inputs()
    if failure == "duplicate":
        params.loc[1, "Taxon"] = "Alnus"
    elif failure == "blank":
        params.loc[0, "Taxon"] = " "
    elif failure == "zero_ppe":
        params.loc[0, "ppe"] = 0
    elif failure == "speed":
        params.loc[0, "fallspeed"] = 0.5
    elif failure == "sd":
        params.loc[0, "ppe.error"] = -1
    else:
        params["ppe"] = params["ppe"].astype(object)
        params.loc[0, "ppe"] = True if failure == "boolean" else "0.7"
    with pytest.raises(ValidationError):
        prepare_forward_inputs(params, rings, [0.6, 0.1, 0.3], ForwardConfig(2, 20))


@pytest.mark.parametrize(
    "cover",
    [
        [60, 10, 30],
        [0.5, 0.5],
        [0.6, 0.1, -0.3],
        [0.6, np.nan, 0.3],
        [True, 0, 0],
        ["0.6", "0.1", "0.3"],
    ],
)
def test_regional_units_and_scalar_types_are_not_inferred(cover: object) -> None:
    with pytest.raises(ValidationError):
        prepare_forward_inputs(*_inputs(), cover, ForwardConfig(2, 20))


@pytest.mark.parametrize("method", ["gpm neutral", "gpm unstable"])
def test_narrow_gpm_negative_kernel_refused(method: str) -> None:
    params, _ = _inputs()
    edges = np.array([10.0, 15.0, 25.0, 100.0, 100000.0])
    area = np.pi * np.diff(edges**2)
    rings = pd.DataFrame(
        {
            "inner": edges[:-1],
            "outer": edges[1:],
            "mean": (edges[:-1] + edges[1:]) / 2,
            "ring": area,
            "terrestrial": area,
        }
    )
    with pytest.raises(ValidationError) as raised:
        prepare_forward_inputs(
            params,
            rings,
            [0.6, 0.1, 0.3],
            ForwardConfig(2, 20, distance_weighting=method),
        )
    assert raised.value.reason_code == "unsupported_forward_kernel_geometry"


def test_explicit_zero_regional_support() -> None:
    params, rings = _inputs()
    rings.loc[2:, "terrestrial"] = 0
    result = prepare_forward_inputs(
        params, rings, [0.6, 0.1, 0.3], ForwardConfig(2, 20)
    )
    np.testing.assert_array_equal(result.regional_deposition, np.zeros(3))


@pytest.mark.parametrize("container", ["array", "list", "tuple"])
def test_unresolved_regional_cover_refuses_before_deposition(container: str) -> None:
    values = np.array([0.6, 0.1, 0.3])
    cover: object = np.ma.array(values, mask=[True, False, False])
    if container != "array":
        nested = [np.ma.array(values[0], mask=True), values[1], values[2]]
        cover = nested if container == "list" else tuple(nested)
    with patch("bijux_pollenomics_lra.workflows.forward.calK") as kernel:
        with pytest.raises(ValidationError, match="regional_cover contains masked"):
            prepare_forward_inputs(*_inputs(), cover, ForwardConfig(2, 20))
        kernel.assert_not_called()


@pytest.mark.parametrize("object_values", [False, True])
def test_false_regional_cover_mask_preserves_complete_preparation(
    object_values: bool,
) -> None:
    cover = np.array([0.6, 0.1, 0.3], dtype=object if object_values else float)
    masked = np.ma.array(cover, mask=[False, False, False])
    # Fixed deposition isolates admission and preserves the complete public
    # preparation path without repeating source-kernel numerical comparisons.
    with patch(
        "bijux_pollenomics_lra.workflows.forward.calK",
        return_value=pd.DataFrame(np.ones((4, 3))),
    ):
        expected = prepare_forward_inputs(*_inputs(), cover, ForwardConfig(2, 20))
        actual = prepare_forward_inputs(*_inputs(), masked, ForwardConfig(2, 20))
    for descriptor in fields(expected):
        baseline = getattr(expected, descriptor.name)
        observed = getattr(actual, descriptor.name)
        if isinstance(baseline, np.ndarray):
            np.testing.assert_array_equal(observed, baseline)
            assert observed.dtype == baseline.dtype
            assert observed.tobytes() == baseline.tobytes()
            assert not observed.flags.writeable
            with pytest.raises(ValueError):
                observed.setflags(write=True)
        else:
            assert observed == baseline


@pytest.mark.parametrize("land", [Fraction(1, 10**400), np.nextafter(0.0, 1.0)])
def test_forward_refuses_positive_terrestrial_support_lost_to_zero(
    land: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    params, rings = _inputs()
    rings["terrestrial"] = rings["terrestrial"].astype(object)
    rings.loc[2, "terrestrial"] = land

    def unexpected_kernel(*args: object, **kwargs: object) -> None:
        raise AssertionError("Lost support reached the deposition kernel")

    monkeypatch.setattr(
        "bijux_pollenomics_lra.workflows.forward.calK", unexpected_kernel
    )
    with pytest.raises(ValidationError, match="positive.*support"):
        prepare_forward_inputs(params, rings, [0.6, 0.1, 0.3], ForwardConfig(2, 20))


def test_forward_refuses_active_zero_gpm_ring_but_accepts_inactive_zero() -> None:
    params, _ = _inputs()
    edges = np.array([10.0, 20.0, 100.0, 500.0])
    area = np.pi * np.diff(edges**2)
    rings = pd.DataFrame(
        {
            "inner": edges[:-1],
            "outer": edges[1:],
            "mean": (edges[:-1] + edges[1:]) / 2,
            "ring": area,
            "terrestrial": area.copy(),
        }
    )
    config = ForwardConfig(2, 20, distance_weighting="gpm neutral")
    with pytest.raises(ValidationError, match="positive.*kernel"):
        prepare_forward_inputs(params, rings, [0.6, 0.1, 0.3], config)
    rings.loc[0, "terrestrial"] = 0
    prepared = prepare_forward_inputs(params, rings, [0.6, 0.1, 0.3], config)
    assert prepared.full_terrestrial_fraction[0] == 0
    np.testing.assert_array_equal(prepared.full_k[0], np.zeros(3))


def test_forward_zero_regional_kernel_depends_on_its_land_support(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    params, rings = _inputs()
    kernels = pd.DataFrame(np.ones((len(rings), 3)))
    kernels.iloc[2, 1] = 0
    monkeypatch.setattr(
        "bijux_pollenomics_lra.workflows.forward.calK", lambda *_: kernels
    )
    with pytest.raises(ValidationError, match="positive.*kernel"):
        prepare_forward_inputs(params, rings, [0.6, 0.1, 0.3], ForwardConfig(2, 20))
    rings.loc[2, "terrestrial"] = 0
    prepared = prepare_forward_inputs(
        params, rings, [0.6, 0.1, 0.3], ForwardConfig(2, 20)
    )
    assert prepared.full_terrestrial_fraction[2] == 0
    assert prepared.full_k[2, 1] == 0


def test_forward_validates_thin_annulus_relative_to_physical_area() -> None:
    params, rings = _inputs()
    outer = 10.0 + 1e-12
    area = np.pi * (outer - 10.0) * (outer + 10.0)
    rings.loc[0, ["outer", "mean", "ring", "terrestrial"]] = [outer, 10.0, area, area]
    rings.loc[1, "inner"] = outer
    rings.loc[1, "ring"] = (
        np.pi * (rings.loc[1, "outer"] - outer) * (rings.loc[1, "outer"] + outer)
    )
    rings.loc[1, "terrestrial"] = rings.loc[1, "ring"] * 0.7
    prepared = prepare_forward_inputs(
        params, rings, [0.6, 0.1, 0.3], ForwardConfig(2, 20)
    )
    assert prepared.terrestrial_fraction[0] == 1.0
    rings.loc[0, ["ring", "terrestrial"]] = [1e-9, 1e-9]
    with pytest.raises(ValidationError, match="circular annulus area"):
        prepare_forward_inputs(params, rings, [0.6, 0.1, 0.3], ForwardConfig(2, 20))
    rings.loc[0, ["ring", "terrestrial"]] = [area, np.nextafter(area, np.inf)]
    with pytest.raises(ValidationError, match="terrestrial area"):
        prepare_forward_inputs(params, rings, [0.6, 0.1, 0.3], ForwardConfig(2, 20))


def test_forward_refuses_shore_offset_rounded_to_boundary() -> None:
    params, rings = _inputs()
    rings["inner"] = rings["inner"].astype(object)
    rings.iloc[0, 0] = cast(Any, Fraction(10) + Fraction(1, 2**52))
    with pytest.raises(ValidationError, match="shore"):
        prepare_forward_inputs(params, rings, [0.6, 0.1, 0.3], ForwardConfig(2, 20))


def test_forward_refuses_conflicting_taxon_alias_before_reduction() -> None:
    params, rings = _inputs()
    params["species"] = ["Pinus", "Betula", "Alnus"]
    with pytest.raises(ValidationError, match="multiple taxon identity"):
        prepare_forward_inputs(params, rings, [0.6, 0.1, 0.3], ForwardConfig(2, 20))


def test_direct_prepared_inputs_detach_buffers_and_preserve_metadata() -> None:
    from dataclasses import replace

    prepared = prepare_forward_inputs(*_inputs(), [0.6, 0.1, 0.3], ForwardConfig(2, 20))
    ppe = prepared.ppe.copy()
    direct = replace(prepared, ppe=ppe)
    ppe[0] = 99
    assert direct.ppe[0] == pytest.approx(0.7)
    full_k = prepared.full_k.copy()
    direct_kernel = replace(prepared, full_k=full_k)
    original = direct_kernel.full_k[-1, 0]
    full_k[-1, 0] = 99
    assert direct_kernel.full_k[-1, 0] == original
    for name in (
        "local_k",
        "terrestrial_fraction",
        "ppe",
        "regional_deposition",
        "regional_cover",
        "full_k",
        "full_terrestrial_fraction",
        "ring_bounds_m",
    ):
        view = getattr(direct, name)
        expected_shape = view.shape
        with pytest.raises(ValueError):
            view.setflags(write=True)
        view.shape = (view.size,)
        assert getattr(direct, name).shape == expected_shape
        view.dtype = np.uint8
        assert getattr(direct, name).dtype == np.dtype(float)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("taxa", ("Alnus", "Alnus", "Pinus")),
        ("taxa", ("Alnus", "Betula")),
        ("ppe", np.array([np.nan, 1.0, 1.0])),
        ("ppe", np.array([True, False, True])),
        ("ppe", np.array(["0.7", "2.2", "5.5"])),
        ("ppe", pd.Series([0.7, 2.2, 5.5], index=["Betula", "Alnus", "Pinus"])),
        ("regional_cover", np.array([0.3, 0.1, 0.3])),
        ("regional_deposition", np.array([0.0, 0.0, 0.0])),
        ("local_k", np.zeros((1, 3))),
        ("full_k", np.zeros((4, 2))),
        ("terrestrial_fraction", np.array([0.9, 0.7])),
        ("ring_bounds_m", np.array([[10.0, 30.0], [30.0, 100.0]])),
        ("regional_cutoff_m", 90000.0),
        ("regional_cutoff_m", "100000"),
        ("regional_cutoff_m", Fraction(100000) + Fraction(1, 2**100)),
        ("distance_weighting", "unsupported"),
        ("geometry_profile", "unsupported"),
        ("kernel_basin_type", "lake"),
        ("wind_speed_m_s", 4.0),
        ("wind_speed_m_s", Fraction(30000000000000001, 10000000000000000)),
    ],
)
def test_direct_prepared_inputs_refuse_incoherent_fields(
    field: str, value: object
) -> None:
    from dataclasses import replace

    prepared = prepare_forward_inputs(*_inputs(), [0.6, 0.1, 0.3], ForwardConfig(2, 20))
    with pytest.raises(ValidationError):
        replace(prepared, **{field: value})


def test_prepared_local_ring_views_share_immutable_full_support() -> None:
    prepared = prepare_forward_inputs(*_inputs(), [0.6, 0.1, 0.3], ForwardConfig(2, 20))

    def backing(value: np.ndarray) -> object:
        owner: object = value
        while isinstance(owner, np.ndarray) and owner.base is not None:
            owner = owner.base
        return owner

    assert isinstance(backing(prepared.full_k), bytes)
    assert backing(prepared.local_k) is backing(prepared.full_k)
    assert backing(prepared.terrestrial_fraction) is backing(
        prepared.full_terrestrial_fraction
    )


def test_prepared_copy_and_pickle_preserve_immutable_views() -> None:
    import copy
    import pickle

    prepared = prepare_forward_inputs(*_inputs(), [0.6, 0.1, 0.3], ForwardConfig(2, 20))
    for result in (
        copy.copy(prepared),
        copy.deepcopy(prepared),
        pickle.loads(pickle.dumps(prepared)),
    ):
        view = result.local_k
        with pytest.raises(ValueError):
            view.setflags(write=True)
        view.shape = (view.size,)
        assert result.local_k.shape == (2, 3)
        np.testing.assert_array_equal(result.local_k, prepared.local_k)


@pytest.mark.parametrize("field", ["local_k", "full_k"])
def test_direct_prepared_kernel_refuses_nested_unbound_taxon_labels(field: str) -> None:
    from dataclasses import replace

    prepared = prepare_forward_inputs(*_inputs(), [0.6, 0.1, 0.3], ForwardConfig(2, 20))
    rows = [
        pd.Series(row, index=["Pinus", "Betula", "Alnus"])
        for row in getattr(prepared, field)
    ]
    with pytest.raises(ValidationError, match="nested"):
        replace(prepared, **{field: rows})


def test_direct_prepared_accepts_aligned_top_level_taxon_labels() -> None:
    from dataclasses import replace

    prepared = prepare_forward_inputs(*_inputs(), [0.6, 0.1, 0.3], ForwardConfig(2, 20))
    actual = replace(
        prepared,
        local_k=pd.DataFrame(prepared.local_k, columns=prepared.taxa),
        full_k=pd.DataFrame(prepared.full_k, columns=prepared.taxa),
        ppe=pd.Series(prepared.ppe, index=prepared.taxa),
    )
    np.testing.assert_array_equal(actual.full_k, prepared.full_k)
    np.testing.assert_array_equal(actual.ppe, prepared.ppe)
