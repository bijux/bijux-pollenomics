"""Exact binary64 two-taxon forward boundary and structural-zero controls."""

from fractions import Fraction

import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.checked_two_taxon_forward import (
    checked_two_taxon_forward,
)


def test_underflow_before_large_kernel_is_resolved_exactly() -> None:
    cover = [5e-324, 1.0]
    kernel = [1e308, 1e-15]
    ppe = [0.5, 1.0]
    result = checked_two_taxon_forward(cover, [0, 0], [kernel], [1], ppe)
    exact = [
        Fraction.from_float(cover[i])
        * Fraction.from_float(kernel[i])
        * Fraction.from_float(ppe[i])
        for i in range(2)
    ]
    assert result.local_deposition.tolist() == [float(x) for x in exact]
    assert result.pollen_fraction.tolist() == [float(x / sum(exact)) for x in exact]


def test_structural_zero_is_not_refused() -> None:
    result = checked_two_taxon_forward([0, 1], [0, 0], [[1e308, 1e-15]], [1], [0.5, 1])
    assert result.pollen_fraction.tolist() == [0, 1]


def test_unrepresentable_positive_local_output_refuses() -> None:
    with pytest.raises(ValidationError, match="unrepresentable"):
        checked_two_taxon_forward([5e-324, 1], [0, 0], [[1, 1]], [0.5], [1, 1])


def test_wrong_dimensions_refuse_before_unbounded_work() -> None:
    with pytest.raises(ValidationError):
        checked_two_taxon_forward([1, 0, 0], [0, 0, 0], [[1, 1, 1]], [1], [1, 1, 1])


def test_custom_container_cannot_spoof_fixed_shape() -> None:
    class ListEqual(type):
        def __eq__(cls, other: object) -> bool:
            return other is list

        __hash__ = type.__hash__

    class Spoof(metaclass=ListEqual):
        def __len__(self) -> int:
            raise AssertionError("opaque container was inspected")

    with pytest.raises(ValidationError):
        checked_two_taxon_forward(Spoof(), [0, 0], [[1, 1]], [1], [1, 1])


def test_output_overflow_refuses() -> None:
    with pytest.raises(ValidationError, match="unrepresentable"):
        checked_two_taxon_forward([1, 0], [1e308, 0], [[1e308, 1]], [1], [1e308, 1])
