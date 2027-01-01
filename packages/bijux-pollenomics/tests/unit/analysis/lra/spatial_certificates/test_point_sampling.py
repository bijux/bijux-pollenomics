"""Verify finite point-sampling witnesses and bounded-cover saturation."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.spatial_certificates.point_sampling import (
    point_witnesses,
)


def test_two_feasible_fields_agree_at_samples_and_differ_at_gap() -> None:
    grid = (F(0), F(1), F(2), F(3), F(4))
    a, b, bound = point_witnesses(grid, (F(0), F(4)), F(1, 4))
    assert a == (F(0),) * 5
    assert b == (F(0), F(1, 4), F(1, 2), F(1, 4), F(0))
    assert bound == F(1, 4)
    assert all(
        abs(b[i] - b[j]) <= F(1, 4) * abs(grid[i] - grid[j])
        for i in range(5)
        for j in range(5)
    )
    # Any midpoint estimate incurs at least half the pointwise separation.
    assert max(abs(F(1, 4) - a[2]), abs(F(1, 4) - b[2])) == bound


def test_saturation_zero_smoothness_and_complete_sampling() -> None:
    grid = (F(0), F(1), F(2))
    assert point_witnesses(grid, (F(0),), F(2))[2] == F(1, 2)
    assert point_witnesses(grid, (F(0),), F(0))[2] == 0
    assert point_witnesses(grid, grid, F(1))[2] == 0
    with pytest.raises(ValueError):
        point_witnesses(grid, (), F(1))


def test_sample_identity_must_be_an_exact_coordinate() -> None:
    with pytest.raises(ValueError, match="Samples"):
        point_witnesses((F(0), F(1)), (True,), F(1))  # type: ignore[arg-type]
