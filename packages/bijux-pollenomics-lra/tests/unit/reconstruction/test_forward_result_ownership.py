"""Forward products retain coherent, independently owned numerical evidence."""

from collections.abc import Callable
import copy
from dataclasses import replace
import pickle

import numpy as np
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
