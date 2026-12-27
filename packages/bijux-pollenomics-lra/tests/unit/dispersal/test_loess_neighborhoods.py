"""Supported local-quadratic fits and explicit masked/singular refusals."""

from __future__ import annotations

import numpy as np
import pytest

from bijux_pollenomics_lra.dispersal.kernels import gpm, one_over_d_model
from bijux_pollenomics_lra.dispersal.loess import Loess1D
from bijux_pollenomics_lra.models.errors import ValidationError


class _Unconvertible:
    def __float__(self) -> float:
        raise AssertionError("A masked value must not be converted")


@pytest.mark.parametrize("masked_predictor", [False, True])
def test_mask_is_refused_before_hidden_value_conversion(masked_predictor: bool) -> None:
    ordinary = np.arange(10, dtype=float)
    hidden = np.array(list(ordinary), dtype=object)
    hidden[5] = _Unconvertible()
    masked = np.ma.array(hidden, mask=[False] * 5 + [True] + [False] * 4)
    x, y = (masked, ordinary) if masked_predictor else (ordinary, masked)
    with pytest.raises(ValidationError, match="masked"):
        Loess1D.fit(x, y, span=0.5)


def test_unmasked_arrays_retain_the_ordinary_fit() -> None:
    x = np.arange(10, dtype=float)
    y = 2 * x + 3
    plain = Loess1D.fit(x, y, span=0.5)
    masked = Loess1D.fit(
        np.ma.array(x, mask=False), np.ma.array(y, mask=False), span=0.5
    )
    np.testing.assert_array_equal(masked.values, plain.values)
    np.testing.assert_array_equal(masked.derivatives, plain.derivatives)


def test_masked_prediction_refuses_before_hidden_coordinate_conversion() -> None:
    model = Loess1D.fit(np.arange(10), np.ones(10), span=0.5)
    hidden = np.ma.array([_Unconvertible()], mask=[True])
    with pytest.raises(ValidationError, match="masked prediction"):
        model.predict(hidden)
    with pytest.raises(ValidationError, match="masked prediction"):
        model(np.ma.array(5.0, mask=True))


def test_unmasked_queries_retain_scalar_and_vector_predictions() -> None:
    x = np.arange(10)
    model = Loess1D.fit(x, 2 * x + 3, span=0.5)
    queries = np.array([0, 4.5, 8.5, 9])
    np.testing.assert_array_equal(
        model(np.ma.array(queries, mask=False)), model(queries)
    )
    assert model(np.ma.array(4.5, mask=False)) == model(4.5)


@pytest.mark.parametrize("span", [0.015, 0.3])
def test_sparse_positive_weight_support_refuses_instead_of_biased_constant(
    span: float,
) -> None:
    # Selecting three neighbours leaves the farthest with exactly zero weight.
    with pytest.raises(ValidationError, match="three positive-weight"):
        Loess1D.fit(np.arange(10), np.ones(10), span=span)


def test_positive_weights_alone_do_not_establish_numerical_rank() -> None:
    # Five weighted observations collapse to an indistinguishable cluster at the
    # padded edge in binary64; distinct input tokens alone cannot establish rank.
    x = np.array([0, 1e-200, 2e-200, 3e-200, 4e-200, 1e50])
    with pytest.raises(ValidationError, match="rank"):
        Loess1D.fit(x, np.ones(6), span=1)


@pytest.mark.parametrize("slope", [0.0, 2.0])
def test_supported_constant_and_linear_values_at_edges_and_interior(
    slope: float,
) -> None:
    x = np.arange(10, dtype=float)
    targets = np.array([0, 0.25, 4.5, 8.5, 9])
    model = Loess1D.fit(x, 1 + slope * x, span=0.5)
    np.testing.assert_allclose(model(targets), 1 + slope * targets, rtol=0, atol=2e-13)


def test_sparse_but_supported_quadratic_has_no_degree_fallback() -> None:
    x = np.arange(4, dtype=float)
    targets = np.linspace(0, 3, 13)
    model = Loess1D.fit(x, 1 + 2 * x + x**2, span=1)
    np.testing.assert_allclose(model(targets), 1 + 2 * targets + targets**2, atol=2e-13)


def test_maintained_kernel_constructors_retain_supported_fits() -> None:
    gpm.cache_clear()
    one_over_d_model.cache_clear()
    plume = gpm(0.03, 0.12, 0.25, 3)
    inverse = one_over_d_model()
    assert np.isfinite(plume([0, 100, 100_000])).all()
    assert np.isfinite(inverse([1, 100, 100_000])).all()
