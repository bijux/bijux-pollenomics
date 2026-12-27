"""Forward products retain coherent, independently owned numerical evidence."""

from collections.abc import Callable
import copy
from dataclasses import replace
import pickle

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import ForwardResult, ValidationError, forward_deposition
from bijux_pollenomics_lra.reconstruction.checked_two_taxon_forward import (
    checked_two_taxon_forward,
)


def test_direct_result_owns_immutable_buffers_and_rejects_incoherence() -> None:
    pollen = np.array([0.25, 0.75])
    local = np.array([0.5, 1.0])
    regional = np.array([0.5, 2.0])
    total = np.array([1.0, 3.0])
    result = ForwardResult(pollen, local, regional, total)
    for original in (pollen, local, regional, total):
        original[0] = 99
    np.testing.assert_array_equal(result.pollen_fraction, [0.25, 0.75])
    np.testing.assert_array_equal(result.local_deposition, [0.5, 1.0])
    for array in (
        result.pollen_fraction,
        result.local_deposition,
        result.regional_deposition,
        result.total_deposition,
    ):
        with pytest.raises(ValueError):
            array[0] = 0
        with pytest.raises(ValueError):
            array.setflags(write=True)
    view = result.pollen_fraction
    view.shape = (1, 2)
    assert result.pollen_fraction.shape == (2,)
    view.dtype = np.uint8
    assert result.pollen_fraction.dtype == np.dtype(float)
    with pytest.raises(ValidationError):
        replace(result, total_deposition=np.array([1.0, 4.0]))
    with pytest.raises(ValidationError):
        replace(result, pollen_fraction=np.array([0.5, 0.5]))


@pytest.mark.parametrize("producer", [forward_deposition, checked_two_taxon_forward])
def test_actual_forward_producers_return_immutable_components(
    producer: Callable[..., ForwardResult],
) -> None:
    result = producer([0.25, 0.75], [0.5, 2.0], [[2.0, 1.0]], [1.0], [2.0, 4.0])
    for value in (
        result.pollen_fraction,
        result.local_deposition,
        result.regional_deposition,
        result.total_deposition,
    ):
        with pytest.raises(ValueError):
            value.setflags(write=True)
    np.testing.assert_allclose(
        result.total_deposition, result.local_deposition + result.regional_deposition
    )
    np.testing.assert_allclose(
        result.pollen_fraction, result.total_deposition / result.total_deposition.sum()
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("pollen_fraction", np.array([0.25])),
        ("pollen_fraction", np.array([np.nan, 0.75])),
        ("pollen_fraction", np.array([True, False])),
        ("local_deposition", np.array([-0.5, 1.0])),
        ("regional_deposition", np.array([0.5, np.inf])),
        ("total_deposition", np.array([0.0, 0.0])),
        ("method_profile", ""),
    ],
)
def test_result_refuses_invalid_or_misaligned_components(
    field: str, value: object
) -> None:
    result = ForwardResult(
        np.array([0.25, 0.75]),
        np.array([0.5, 1.0]),
        np.array([0.5, 2.0]),
        np.array([1.0, 3.0]),
    )
    with pytest.raises(ValidationError):
        replace(result, **{field: value})


def test_explicit_array_copy_is_a_mutable_workspace() -> None:
    result = forward_deposition(
        [0.25, 0.75], [0.5, 2.0], [[2.0, 1.0]], [1.0], [2.0, 4.0]
    )
    workspace = result.pollen_fraction.copy()
    workspace[0] = 0
    assert result.pollen_fraction[0] > 0


@pytest.mark.parametrize(
    "copy_result",
    [copy.copy, copy.deepcopy, lambda value: pickle.loads(pickle.dumps(value))],
)
def test_copy_and_pickle_preserve_immutable_views(
    copy_result: Callable[..., ForwardResult],
) -> None:
    result = forward_deposition(
        [0.25, 0.75], [0.5, 2.0], [[2.0, 1.0]], [1.0], [2.0, 4.0]
    )
    restored = copy_result(result)
    view = restored.pollen_fraction
    with pytest.raises(ValueError):
        view.setflags(write=True)
    view.shape = (1, 2)
    assert restored.pollen_fraction.shape == (2,)
    np.testing.assert_array_equal(restored.pollen_fraction, result.pollen_fraction)


def test_finite_mass_normalization_preserves_subnormal_producer_result() -> None:
    regional = np.array([1e308, 1.0000000000000001e307, 8e-16])
    result = forward_deposition(
        [1.0, 0.0, 0.0], regional, [[0.0, 0.0, 0.0]], [0.0], [1.0, 1.0, 1.0]
    )
    expected = regional / regional.sum()
    np.testing.assert_array_equal(result.pollen_fraction, expected)
    assert expected[2] == np.nextafter(0.0, 1.0)
    wrong = expected.copy()
    wrong[2] = np.nextafter(wrong[2], np.inf)
    with pytest.raises(ValidationError):
        replace(result, pollen_fraction=wrong)
    wrong[2] = 0
    with pytest.raises(ValidationError):
        replace(result, pollen_fraction=wrong)


def test_checked_profile_allows_separately_rounded_components_but_refuses_other_values() -> (
    None
):
    result = checked_two_taxon_forward(
        [0.5011121848422556, 0.4988878151577444],
        [0.4470874692740242, 0.726215200566661],
        [[0.8979415356273188, 0.6978703473377672]],
        [0.7],
        [0.5233106026677404, 0.7495291182373753],
    )
    assert not np.array_equal(
        result.local_deposition + result.regional_deposition, result.total_deposition
    )
    with pytest.raises(ValidationError):
        replace(result, total_deposition=np.array([0.7, 0.9]))
    with pytest.raises(ValidationError):
        replace(result, pollen_fraction=np.array([0.1, 0.9]))


def test_checked_profile_refuses_neighbor_with_only_excluded_midpoint() -> None:
    odd_neighbor = np.nextafter(1.0, np.inf)
    with pytest.raises(ValidationError):
        ForwardResult(
            np.array([0.5, 0.5]),
            np.array([1.0, 1.0]),
            np.array([0.0, 0.0]),
            np.array([odd_neighbor, odd_neighbor]),
            method_profile="exact-binary64-one-ring-two-taxon-forward.v1",
        )


def test_checked_profile_accepts_exact_nearest_even_tie() -> None:
    result = checked_two_taxon_forward(
        [1.0, 0.0],
        [0.0, 1.0],
        [[float(np.nextafter(1.0, np.inf)), 1.0]],
        [1.0],
        [1.5, 1.0],
    )
    assert result.local_deposition[0] == result.total_deposition[0]
    assert result.pollen_fraction.sum() == pytest.approx(1.0)


def test_result_refuses_unbound_taxon_labels() -> None:
    with pytest.raises(ValidationError, match="unbound"):
        ForwardResult(
            pd.Series([0.25, 0.75], index=["first", "second"]),
            np.array([0.5, 1.0]),
            np.array([0.5, 2.0]),
            np.array([1.0, 3.0]),
        )


def test_direct_result_refuses_the_producer_lost_positive_quotient() -> None:
    regional = np.array([1e308, np.nextafter(0.0, 1.0)])
    zero = np.zeros(2)
    with pytest.raises(ValidationError, match="underflow"):
        forward_deposition([1.0, 0.0], regional, [[0.0, 0.0]], [0.0], [1.0, 1.0])
    with pytest.raises(ValidationError, match="underflow"):
        ForwardResult(np.array([1.0, 0.0]), zero, regional, regional)
