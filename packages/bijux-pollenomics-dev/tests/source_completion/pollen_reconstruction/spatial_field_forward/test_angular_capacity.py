from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.angular_capacity import (
    repair_allocation,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.angular_mask import (
    mask_extremes,
)


def test_exact_capacity_repair_and_sharp_sensitivity_example() -> None:
    result = repair_allocation((F(1), F(1)), (F(9, 10), F(11, 10)), (F(1), F(0)))
    assert result.allocation == (F(9, 10), F(1, 10))
    assert result.moved == F(1, 10)
    assert 2 * result.moved == F(1, 5)
    original, changed = (F(1), F(1)), (F(9, 10), F(11, 10))
    old = mask_extremes(original, (F(1), F(0)), F(1))
    new = mask_extremes(changed, (F(1), F(0)), F(1))
    assert old.maximum - new.maximum == result.moved
    assert (
        mask_extremes(original, (F(2), F(2)), F(1)).maximum
        == mask_extremes(changed, (F(2), F(2)), F(1)).maximum
    )


def test_exhaustive_equal_total_repair_obeys_half_distance_bound() -> None:
    axis = tuple(product((F(0), F(1, 2), F(1)), repeat=3))
    for original in axis:
        for changed in axis:
            if sum(original) != sum(changed):
                continue
            for selected in axis:
                if any(x > cap for x, cap in zip(selected, original, strict=True)):
                    continue
                result = repair_allocation(original, changed, selected)
                assert sum(result.allocation) == sum(selected)
                assert all(
                    x <= cap for x, cap in zip(result.allocation, changed, strict=True)
                )
                distance = sum(
                    abs(a - b) for a, b in zip(original, changed, strict=True)
                )
                assert 2 * result.moved <= distance
                coefficients = (F(-3), F(1, 2), F(4))
                score_change = sum(
                    (
                        (after - before) * coefficient
                        for before, after, coefficient in zip(
                            selected, result.allocation, coefficients, strict=True
                        )
                    ),
                    F(),
                )
                assert (
                    2 * abs(score_change)
                    <= (max(coefficients) - min(coefficients)) * distance
                )
                assert (
                    sum(
                        abs(a - b)
                        for a, b in zip(result.allocation, selected, strict=True)
                    )
                    == 2 * result.moved
                )


def test_asymmetric_capacity_and_refusals() -> None:
    assert repair_allocation(
        (F(1), F(1)), (F(1, 2), F(2)), (F(1), F(0))
    ).allocation == (F(1, 2), F(1, 2))
    assert repair_allocation((F(1),), (F(0),), (F(0),)).moved == 0
    with pytest.raises(ValueError, match="nonnegative"):
        repair_allocation((F(1),), (F(-1),), (F(0),))
    with pytest.raises(ValueError, match="changed total"):
        repair_allocation((F(1),), (F(1, 2),), (F(1),))
    with pytest.raises(ValueError, match="original capacity"):
        repair_allocation((F(1),), (F(2),), (F(3),))
    with pytest.raises(ValueError, match="same nonempty axis"):
        repair_allocation((F(1),), (F(1), F(1)), (F(1),))
    with pytest.raises(ValueError, match="exact fractions"):
        repair_allocation((1,), (F(1),), (F(1),))  # type: ignore[arg-type]


def test_exact_extrema_respect_equal_total_capacity_error() -> None:
    axis = tuple(product((F(0), F(1, 2), F(1)), repeat=3))
    coefficients = (F(-3), F(1, 2), F(4))
    score_range = max(coefficients) - min(coefficients)
    for original in axis:
        for changed in axis:
            if sum(original) != sum(changed):
                continue
            distance = sum(abs(a - b) for a, b in zip(original, changed, strict=True))
            for mass in (F(1, 2), F(1), F(3, 2), F(2), F(5, 2), F(3)):
                if mass > sum(original):
                    continue
                old = mask_extremes(original, coefficients, mass)
                new = mask_extremes(changed, coefficients, mass)
                assert (
                    2 * mass * abs(old.maximum - new.maximum) <= score_range * distance
                )
                assert (
                    2 * mass * abs(old.minimum - new.minimum) <= score_range * distance
                )
