"""Forward deposition must not silently erase positive taxon support."""

from __future__ import annotations

import numpy as np
import pytest

from bijux_pollenomics_lra.api import ValidationError, forward_deposition
from bijux_pollenomics_lra.reconstruction.optimized import love_pollen


@pytest.mark.parametrize("consumer", ["forward", "love"])
@pytest.mark.parametrize(
    "cover,kernels,ppe",
    [
        ([0.5, 0.5], [[1e-323, 5e-324]], [1.0, 1.0]),
        ([5e-324, 1.0], [[1e308, 1e-16]], [0.5, 1.0]),
        (
            [0.5, 0.5],
            [[np.nextafter(1.0, 0.0), 1.0]],
            [2 * np.finfo(float).tiny, 2.0],
        ),
    ],
)
def test_forward_refuses_unrepresentable_positive_deposition(
    consumer: str, cover: list[float], kernels: list[list[float]], ppe: list[float]
) -> None:
    with np.errstate(under="ignore"), pytest.raises(ValidationError, match="underflow"):
        if consumer == "forward":
            forward_deposition(cover, [0.0, 0.0], kernels, [1.0], ppe)
        else:
            love_pollen(cover, [0.0, 0.0], kernels, [1.0], ppe)


def test_forward_ignores_inactive_tiny_component() -> None:
    result = forward_deposition(
        [0.5, 0.5], [1.0, 1.0], [[1e-323, 1e-323]], [0.0], [1.0, 1.0]
    )
    np.testing.assert_array_equal(result.pollen_fraction, [0.5, 0.5])
    np.testing.assert_array_equal(result.local_deposition, [0.0, 0.0])


def test_forward_accepts_exact_subnormal_products() -> None:
    with np.errstate(under="raise"):
        result = forward_deposition(
            [0.5, 0.5], [0.0, 0.0], [[1e-323, 2e-323]], [1.0], [1.0, 1.0]
        )
    np.testing.assert_array_equal(result.local_deposition, [5e-324, 1e-323])
    np.testing.assert_array_equal(result.pollen_fraction, [1 / 3, 2 / 3])


@pytest.mark.parametrize("consumer", ["forward", "love"])
def test_forward_refuses_support_loss_during_normalization(consumer: str) -> None:
    with np.errstate(under="ignore"), pytest.raises(ValidationError, match="underflow"):
        if consumer == "forward":
            forward_deposition(
                [0.5, 0.5], [5e-324, 2.0], [[0.0, 0.0]], [0.0], [1.0, 1.0]
            )
        else:
            love_pollen([0.5, 0.5], [5e-324, 2.0], [[0.0, 0.0]], [0.0], [1.0, 1.0])


def test_forward_preserves_exact_subnormal_fraction() -> None:
    result = forward_deposition(
        [0.5, 0.5], [5e-324, 1.0], [[0.0, 0.0]], [0.0], [1.0, 1.0]
    )
    np.testing.assert_array_equal(result.pollen_fraction, [5e-324, 1.0])


def test_love_refuses_support_loss_when_normalizing_candidate_cover() -> None:
    with pytest.raises(ValidationError, match="underflow"):
        love_pollen([5e-324, 2.0], [1.0, 1.0], [[1.0, 1.0]], [1.0], [1.0, 1.0])
