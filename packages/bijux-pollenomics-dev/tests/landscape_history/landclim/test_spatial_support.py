"""Exercise source grid, overlap and physical transfer boundaries."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.spatial_support import (
    aligned_axis,
    common_area,
    transfer_uniform,
    weighted_fraction,
)


def test_twelve_native_cells_require_edge_alignment() -> None:
    centers = [10 + (i + 0.5) / 12 for i in range(12)]
    assert aligned_axis(centers, 10) == tuple(range(12))
    with pytest.raises(ValueError, match="overlay required"):
        aligned_axis([x + 1 / 24 for x in centers], 10)
    with pytest.raises(ValueError, match="ascending"):
        aligned_axis(list(reversed(centers)), 10)


def test_transfer_conserves_and_refuses_overlap() -> None:
    atoms = {"left": F(3), "right": F(7)}
    assert transfer_uniform(F(10), atoms, [["left"], ["right"]]) == ((F(3), F(7)), F(0))
    assert transfer_uniform(F(10), atoms, [["left"]]) == ((F(3),), F(7))
    with pytest.raises(ValueError, match="overlap"):
        transfer_uniform(F(10), atoms, [["left"], ["left"]])


def test_actual_intersection_not_equal_marginal_coverage() -> None:
    areas = [F(1, 5)] * 5
    assert common_area(
        areas, [True, True, True, False, False], [False, False, True, True, True]
    ) == F(1, 5)
    assert (
        common_area(
            areas,
            [True, False, False, False, False],
            [False, True, False, False, False],
        )
        == 0
    )


def test_weighted_values_and_missing_support_remain_distinct() -> None:
    assert weighted_fraction([0.4, 0.4], [1.0, 2.0]) == pytest.approx((3.0, 0.0, 0.4))
    assert weighted_fraction([0.0, 1.0], [2.0, 1.0])[2] == pytest.approx(1 / 3)
    assert weighted_fraction([0.0, None], [1.0, 2.0]) == (1.0, 2.0, None)
