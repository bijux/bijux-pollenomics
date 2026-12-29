"""Forward deposition must not silently erase positive taxon support."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import ValidationError, forward_deposition
from bijux_pollenomics_lra.reconstruction.optimized import love_pollen


def test_forward_refuses_positive_cover_lost_before_conversion() -> None:
    tiny = Fraction(1, 2**1080)
    with pytest.raises(ValidationError, match="rounded to zero"):
        forward_deposition(
            [tiny, 1 - tiny], [0.0, 0.0], [[1.0, 1.0]], [1.0], [2.0**1000, 2.0**-80]
        )


@pytest.mark.parametrize(
    "cover",
    [
        [Decimal("1e-400"), Decimal(1)],
        pd.Index([Fraction(1, 2**1080), Fraction(1)], dtype=object),
        pd.Series([Fraction(1, 2**1080), Fraction(1)], dtype=object),
    ],
)
def test_forward_checks_supported_source_containers(cover: object) -> None:
    with pytest.raises(ValidationError, match="rounded to zero"):
        forward_deposition(cover, [0.0, 0.0], [[1.0, 1.0]], [1.0], [1.0, 1.0])


def test_forward_refuses_opaque_source_before_float_conversion() -> None:
    class Opaque:
        def __float__(self) -> float:
            return 0.0

    with pytest.raises(ValidationError, match="uninspectable zero"):
        forward_deposition([Opaque(), 1.0], [0.0, 0.0], [[1.0, 1.0]], [1.0], [1.0, 1.0])

    class CustomList(list[float]):
        pass

    with pytest.raises(ValidationError, match="uninspectable zero"):
        forward_deposition(
            CustomList([0.0, 1.0]), [0.0, 0.0], [[1.0, 1.0]], [1.0], [1.0, 1.0]
        )

    result = forward_deposition(
        pd.RangeIndex(2), [0.0, 0.0], [[1.0, 1.0]], [1.0], [1.0, 1.0]
    )
    np.testing.assert_array_equal(result.pollen_fraction, [0.0, 1.0])


def test_forward_accepts_positive_custom_sources_after_one_conversion() -> None:
    class Once:
        def __init__(self, value: float) -> None:
            self.value = value
            self.calls = 0

        def __float__(self) -> float:
            self.calls += 1
            assert self.calls == 1
            return self.value

    class CustomArray(np.ndarray):
        pass

    class CustomSeries(pd.Series):
        pass

    first, second = Once(0.25), Once(0.75)
    for cover in (
        [first, second],
        np.array([0.25, 0.75]).view(CustomArray),
        CustomSeries([0.25, 0.75]),
    ):
        result = forward_deposition(cover, [0.0, 0.0], [[1.0, 1.0]], [1.0], [1.0, 1.0])
        np.testing.assert_array_equal(result.pollen_fraction, [0.25, 0.75])
    assert first.calls == second.calls == 1
    for cover in (np.array([0.0, 1.0]).view(CustomArray), CustomSeries([0.0, 1.0])):
        result = forward_deposition(cover, [0.0, 0.0], [[1.0, 1.0]], [1.0], [1.0, 1.0])
        np.testing.assert_array_equal(result.pollen_fraction, [0.0, 1.0])


def test_forward_respects_one_custom_series_conversion() -> None:
    class TransformedSeries(pd.Series):
        calls = 0

        def __array__(self, dtype: object = None, copy: object = None) -> np.ndarray:
            self.calls += 1
            assert self.calls == 1
            return np.array([0.5, 0.5], dtype=dtype)

    source = TransformedSeries([0.25, 0.75])
    result = forward_deposition(source, [0.0, 0.0], [[1.0, 1.0]], [1.0], [1.0, 1.0])
    np.testing.assert_array_equal(result.pollen_fraction, [0.5, 0.5])
    assert source.calls == 1


def test_forward_accepts_representable_neighbor_and_genuine_zero() -> None:
    for tiny in (Fraction(1, 2**1074), Fraction(0)):
        result = forward_deposition(
            [tiny, 1 - tiny], [0.0, 0.0], [[1.0, 1.0]], [1.0], [1.0, 1.0]
        )
        assert result.pollen_fraction[0] == float(tiny)


@pytest.mark.parametrize(
    "cover",
    [
        pd.Series([0.0, 1.0], dtype="Float64"),
        pd.Series([0, 1], dtype="Int64"),
        pd.Index([0.0, 1.0], dtype="Float64"),
        pd.Index([0, 1], dtype="Int64"),
        np.ma.array([0.0, 1.0], mask=[False, False]),
    ],
)
def test_forward_accepts_inspectable_numeric_containers(cover: object) -> None:
    result = forward_deposition(cover, [0.0, 0.0], [[1.0, 1.0]], [1.0], [1.0, 1.0])
    np.testing.assert_array_equal(result.pollen_fraction, [0.0, 1.0])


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
