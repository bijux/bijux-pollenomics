"""Exact source-free controls for the declared activity box."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.lead210.constant_accumulation import (
    ActivityInterval,
    RateBounds,
    paired_rate_bounds,
    rectangular_rate_bounds,
)


def bounds(a: tuple[int, int], b: tuple[int, int]) -> RateBounds:
    return rectangular_rate_bounds(
        ActivityInterval(F(a[0]), F(a[1])),
        ActivityInterval(F(b[0]), F(b[1])),
        decay=F(1, 2),
        mass_gap=F(4),
    )


def test_exact_and_disjoint_boxes_have_sharp_ratio_endpoints() -> None:
    exact = bounds((4, 4), (2, 2))
    assert (exact.scale, exact.maximum_ratio, exact.minimum_ratio) == (F(2), F(2), F(2))
    interval = bounds((4, 6), (1, 2))
    assert (interval.maximum_ratio, interval.minimum_ratio) == (F(6), F(2))


def test_equal_or_zero_boundaries_give_unattained_infinite_or_zero_limits() -> None:
    assert bounds((1, 2), (1, 2)).minimum_ratio == 1
    assert bounds((2, 3), (0, 1)).maximum_ratio is None
    both = bounds((0, 1), (0, 1))
    assert both.maximum_ratio is None and both.minimum_ratio == 1


@pytest.mark.parametrize("a,b", [((2, 2), (2, 2)), ((1, 1), (2, 2)), ((1, 2), (0, 0))])
def test_equal_reversed_or_zero_activity_cannot_be_a_rate(
    a: tuple[int, int], b: tuple[int, int]
) -> None:
    with pytest.raises(ValueError, match="no positive"):
        bounds(a, b)


def test_joint_pairs_do_not_gain_unobserved_marginal_combinations() -> None:
    joint = paired_rate_bounds(
        ((F(3), F(2)), (F(6), F(4))), decay=F(1, 2), mass_gap=F(4)
    )
    assert joint.maximum_ratio == joint.minimum_ratio == F(3, 2)
    marginal = bounds((3, 6), (2, 4))
    assert marginal.maximum_ratio == 3 and marginal.minimum_ratio == 1


@pytest.mark.parametrize("decay,mass_gap", [(F(0), F(1)), (F(1), F(0)), (F(-1), F(1))])
def test_nonpositive_decay_or_mass_gap_is_refused(decay: F, mass_gap: F) -> None:
    with pytest.raises(ValueError, match="positive decay"):
        rectangular_rate_bounds(
            ActivityInterval(F(2), F(2)),
            ActivityInterval(F(1), F(1)),
            decay=decay,
            mass_gap=mass_gap,
        )


def test_distinct_histories_have_the_same_activity_profile() -> None:
    # t1=m, log(S1/r1)=0; t2=2m, log(S2/r2)=t2/2=m.
    for mass in (F(0), F(1, 4), F(1, 2), F(1)):
        age_1 = mass
        age_2 = 2 * mass
        log_activity_1 = -age_1
        log_activity_2 = age_2 / 2 - age_2
        assert log_activity_1 == log_activity_2
        if mass:
            assert age_1 != age_2


def test_whole_lake_normalization_removes_a_scale_but_not_history() -> None:
    # Two equal-area basins have local activity multipliers 3/2 and 1/2.
    local, other = F(3, 2), F(1, 2)
    total = (local + other) / 2
    assert total == 1
    # With total known and mean focusing fixed to one, supply and focusing
    # are fixed here. A core alone also permits S=3/2 and focusing=1.
    assert local == F(1) * F(3, 2) == F(3, 2) * F(1)
    alternate_other_focusing = other / F(3, 2)
    assert (F(1) + alternate_other_focusing) / 2 != 1
