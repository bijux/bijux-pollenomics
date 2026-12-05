"""Admission applies before likelihood-owned dense matrices are allocated."""

from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.likelihood.homogeneous_likelihood import (
    DEFAULT_MAX_MATRIX_BYTES,
    _admit_matrix,
    fit_homogeneous_likelihood,
    homogeneous_cover_to_mixture,
    homogeneous_vertices,
)
from bijux_pollenomics_lra.reconstruction.likelihood.shared_ppe_likelihood import (
    fit_shared_ppe_likelihood,
)


def test_square_boundary_and_override() -> None:
    y, _ = homogeneous_vertices([1, 1], [0, 0], max_matrix_bytes=32)
    assert y.shape == (2, 2)
    with pytest.raises(ValidationError, match="matrix.*budget"):
        homogeneous_vertices([1, 1], [0, 0], max_matrix_bytes=31)
    assert fit_homogeneous_likelihood(
        [1, 1], [1, 1], [0, 0], max_matrix_bytes=32
    ).converged
    assert homogeneous_cover_to_mixture(
        [0.5, 0.5], [1, 1], [0, 0], max_matrix_bytes=32
    ).shape == (2,)


def test_default_boundary_without_allocating_matrix() -> None:
    _admit_matrix(2896, 2896, DEFAULT_MAX_MATRIX_BYTES, "test")
    with pytest.raises(ValidationError, match="matrix.*budget"):
        _admit_matrix(2897, 2897, DEFAULT_MAX_MATRIX_BYTES, "test")


def test_square_refuses_before_diagonal_allocation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("diagonal allocation reached")

    monkeypatch.setattr(np, "diag", forbidden)
    with pytest.raises(ValidationError, match="matrix.*budget"):
        homogeneous_vertices([1, 1, 1], [0, 0, 0], max_matrix_bytes=71)


def test_shared_rectangular_refuses_before_covariance_and_rng() -> None:
    class Forbidden:
        def __array__(self, *args: object, **kwargs: object) -> np.ndarray:
            raise AssertionError("covariance conversion reached")

    with pytest.raises(ValidationError, match="matrix.*budget"):
        fit_shared_ppe_likelihood(
            [1, 1],
            [1, 1],
            [1, 1],
            [0, 0],
            Forbidden(),
            [1, 1],
            [[1, 1], [1, 1]],
            [1, 1],
            draws=3,
            seed=0,
            max_matrix_bytes=47,
        )


def test_shared_background_refuses_before_rng(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("RNG reached")

    monkeypatch.setattr(np.random, "default_rng", forbidden)
    with pytest.raises(ValidationError, match="background.*matrix.*budget"):
        fit_shared_ppe_likelihood(
            [1, 1],
            [1, 1],
            [1, 1],
            [0, 0],
            [[0, 0], [0, 0]],
            [1, 1],
            [[1, 1]] * 5,
            [1] * 5,
            draws=2,
            seed=0,
            max_matrix_bytes=63,
        )


def test_shared_exact_rectangular_budget_preserves_result() -> None:
    args = (
        [9, 6],
        [8, 7],
        [2.0, 3.0],
        [0.2, 0.0],
        [[0.04, 0.0], [0.0, 0.0]],
        [0.4, 0.6],
        [[0.8, 0.7], [0.0, 0.0], [0.2, 0.3]],
        [1.0, 1.0, 1.0],
    )
    original = fit_shared_ppe_likelihood(*args, draws=3, seed=20261002)
    bounded = fit_shared_ppe_likelihood(
        *args, draws=3, seed=20261002, max_matrix_bytes=48
    )
    np.testing.assert_array_equal(bounded.ppe_draws, original.ppe_draws)
    np.testing.assert_array_equal(bounded.local_cover, original.local_cover)


@pytest.mark.parametrize("budget", [0, -1, True, 1.5])
def test_invalid_budget_refused(budget: Any) -> None:
    with pytest.raises(ValidationError):
        homogeneous_vertices([1, 1], [0, 0], max_matrix_bytes=budget)
