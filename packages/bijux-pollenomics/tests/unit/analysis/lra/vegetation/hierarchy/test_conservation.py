"""Basis-witness checks for an explicit hierarchy allocation."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.vegetation.hierarchy.conservation import (
    column_residuals,
    map_cover,
)


def test_partition_missing_and_overlapping_categories() -> None:
    partition = ((F(1), F(0)), (F(0), F(1)))
    missing = ((F(1), F(0)), (F(0), F(0)))
    overlap = ((F(1), F(0)), (F(1), F(1)))
    assert column_residuals(partition) == (0, 0)
    assert column_residuals(missing) == (0, -1)
    assert column_residuals(overlap) == (1, 0)
    assert sum(map_cover(missing, (F(0), F(1)))) == 0
    assert sum(map_cover(overlap, (F(1), F(0)))) == 2


def test_fractional_and_explicit_unresolved_allocations() -> None:
    matrix = ((F(1, 2), F(0)), (F(1, 2), F(1)))
    assert column_residuals(matrix) == (0, 0)
    assert map_cover(matrix, (F(1, 2), F(1, 2))) == (F(1, 4), F(3, 4))
    with pytest.raises(ValueError):
        column_residuals(((F(1),), (F(0), F(1))))
    with pytest.raises(ValueError):
        map_cover(matrix, (F(1, 2), F(1, 4)))
