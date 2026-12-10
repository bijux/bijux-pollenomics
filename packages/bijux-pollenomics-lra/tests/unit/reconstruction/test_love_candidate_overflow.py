"""Positive optimizer candidates retain their proportions when their sum overflows."""

from __future__ import annotations

from fractions import Fraction

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.optimized import (
    _prepare_objective,
    love_pollen,
    tf,
)


def test_love_forward_and_objective_preserve_overflowing_cover_scale() -> None:
    region = [1.0, 0.0]
    kernel = [[1.0, 1.0]]
    area = [1.0]
    ppe = [1.0, 1.0]
    with np.errstate(over="raise"):
        actual = love_pollen([1e308, 1e308], region, kernel, area, ppe)
        objective = tf([1e308, 1e308], region, kernel, area, [0.749, 0.249], ppe)
    np.testing.assert_array_equal(actual, [0.75, 0.25])
    assert objective == pytest.approx(0, abs=1e-15)


def test_love_preserves_overflowing_total_deposition() -> None:
    with np.errstate(over="raise"):
        actual = love_pollen(
            [1.0, 1.0], [1e308, 1e308], [[0.0, 0.0]], [1.0], [1.0, 1.0]
        )
    np.testing.assert_array_equal(actual, [0.5, 0.5])


@pytest.mark.parametrize("field", ["cover", "regional"])
def test_love_overflow_retains_representable_subnormal_tail(field: str) -> None:
    large = [1e308, 1e308, 1e-15]
    cover = large if field == "cover" else [1.0, 1.0, 1.0]
    regional = large if field == "regional" else [0.0, 0.0, 0.0]
    kernels = [[1.0, 1.0, 1.0]] if field == "cover" else [[0.0, 0.0, 0.0]]
    expected = [Fraction.from_float(value) for value in large]
    expected_mass = sum(expected, Fraction())
    with np.errstate(over="raise"):
        actual = love_pollen(cover, regional, kernels, [1.0], [1.0, 1.0, 1.0])
    np.testing.assert_array_equal(
        actual, [float(value / expected_mass) for value in expected]
    )


@pytest.mark.parametrize("field", ["cover", "regional"])
def test_love_overflow_refuses_unrepresentable_positive_tail(field: str) -> None:
    large = [1e308, 1e308, 5e-324]
    cover = large if field == "cover" else [1.0, 1.0, 1.0]
    regional = large if field == "regional" else [0.0, 0.0, 0.0]
    kernels = [[1.0, 1.0, 1.0]] if field == "cover" else [[0.0, 0.0, 0.0]]
    with pytest.raises(ValidationError, match="underflow"):
        love_pollen(cover, regional, kernels, [1.0], [1.0, 1.0, 1.0])


def test_signed_and_nonfinite_regional_source_behavior_is_retained() -> None:
    signed = love_pollen([1.0, 1.0], [-1.0, 2.0], [[1.0, 1.0]], [1.0], [1.0, 1.0])
    np.testing.assert_array_equal(signed, [-0.25, 1.25])
    nonfinite = love_pollen(
        [1.0, 1.0], [float("nan"), 2.0], [[1.0, 1.0]], [1.0], [1.0, 1.0]
    )
    assert np.isnan(nonfinite).all()


def test_seeded_ordinary_candidate_objectives_preserve_source_arithmetic() -> None:
    generator = np.random.default_rng(73)
    regional = np.array([1.0, 0.2, 0.4])
    kernels = np.array([[0.2, 0.4, 0.6], [0.8, 0.6, 0.4]])
    area = np.array([0.8, 0.4])
    ppe = np.array([1.0, 2.0, 3.0])
    observed = np.array([0.3, 0.4, 0.3])
    objective = _prepare_objective(regional, kernels, area, observed, ppe)
    for candidate in generator.random((100, 3)):
        cover = candidate / candidate.sum()
        local = np.sum(kernels * (cover * ppe)[None, :] * area[:, None], axis=0)
        total = local + regional
        predicted = total / total.sum()
        expected = np.sqrt(np.sum((np.log(predicted) - np.log(observed + 0.001)) ** 2))
        assert objective(candidate) == expected
