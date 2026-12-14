"""Exact sector-selection ranges for tied finite angular masks."""

from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.angular_mask import (
    mask_extremes,
)


def test_every_discrete_tied_sector_value_matches_its_capacity_interval() -> None:
    grid = (F(0), F(1, 2), F(1))
    for capacities in product(grid, repeat=3):
        total = sum(capacities, F())
        for mass in grid:
            if not 0 < mass <= total:
                continue
            optimum = mask_extremes(capacities, (F(-2),) * 3, mass)
            allocations = [
                x
                for x in product(grid, repeat=3)
                if sum(x, F()) == mass
                and all(v <= cap for v, cap in zip(x, capacities, strict=True))
            ]
            assert optimum.maximum == optimum.minimum == -2
            assert allocations
            for index, capacity in enumerate(capacities):
                lower = max(F(0), mass - (total - capacity))
                upper = min(capacity, mass)
                values = {row[index] for row in allocations}
                assert values == {x for x in grid if lower <= x <= upper}


def test_cutoff_residual_limits_each_tied_sector() -> None:
    capacities = (F(1), F(1), F(1), F(1))
    coefficients = (F(3), F(2), F(2), F(-1))
    mass = F(2)
    optimum = mask_extremes(capacities, coefficients, mass)
    assert optimum.maximum == F(5, 2)
    for split in (F(0), F(1, 2), F(1)):
        allocation = (F(1), split, 1 - split, F(0))
        assert sum(allocation, F()) == mass
        assert (
            sum((x * c for x, c in zip(allocation, coefficients, strict=True)), F())
            / mass
            == optimum.maximum
        )


def test_excess_mass_is_refused() -> None:
    with pytest.raises(ValueError, match="Retained mass"):
        mask_extremes((F(1), F(1)), (F(2), F(2)), F(5, 2))
