"""Exact support and conditional CRS inventory sensitivity controls."""

from decimal import Decimal, localcontext
from fractions import Fraction as F
from math import log

import pytest

from bijux_pollenomics.analysis.chronology.lead210.inventory import (
    Inventory,
    age_enclosure,
    finite_age_bounds,
    finite_age_error_bound,
    inventory_age,
    physically_admissible_unsupported,
    sufficient_remaining_for_age_error,
    unsupported_support,
    unsupported_variance,
)


def test_joint_inventory_family_preserves_shared_inputs() -> None:
    decay = F(1, 10)
    pairs = (Inventory(F(100), F(50)), Inventory(F(200), F(100)))
    assert finite_age_bounds(pairs, decay) == pytest.approx((10 * log(2), 10 * log(2)))
    assert finite_age_error_bound(pairs[0], (pairs[1],), decay) < F(1, 10**30)
    assert finite_age_error_bound(pairs[0], (Inventory(F(200), F(50)),), decay) >= F(
        69, 10
    )
    # Independent Cartesian combinations would falsely add 0 and 10 log(4).
    assert inventory_age(Inventory(F(200), F(50)), decay) == pytest.approx(10 * log(4))
    assert inventory_age(Inventory(F(100), F(100)), decay) == 0


@pytest.mark.parametrize(
    "ratio", [F(1), F(3, 2), F(2), F(999, 7), F(10**20 + 1, 10**20)]
)
def test_rational_log_enclosure_against_high_precision_decimal(ratio: F) -> None:
    lower, upper = age_enclosure(Inventory(ratio, F(1)), F(1))
    with localcontext() as context:
        context.prec = 150
        actual = (Decimal(ratio.numerator) / Decimal(ratio.denominator)).ln()
        low = Decimal(lower.numerator) / Decimal(lower.denominator)
        high = Decimal(upper.numerator) / Decimal(upper.denominator)
        assert low <= actual <= high


def test_physical_inventory_and_empty_family_refusals() -> None:
    for initial, remaining in ((F(1), F(0)), (F(1), F(2)), (F(0), F(0))):
        with pytest.raises(ValueError):
            Inventory(initial, remaining)
    with pytest.raises(ValueError, match="nonempty"):
        finite_age_bounds((), F(1))
    with pytest.raises(ValueError, match="positive decay"):
        inventory_age(Inventory(F(1), F(1)), F(0))


def test_background_covariance_and_negative_observation_are_retained() -> None:
    assert unsupported_variance(F(4), F(1), F(1)) == 3
    assert unsupported_variance(F(4), F(1), F(0)) == 5
    assert unsupported_variance(F(4), F(1), F(-1)) == 7
    assert unsupported_support((F(4), F(6)), (F(5), F(7))) == (F(-3), F(1))
    assert physically_admissible_unsupported((F(4), F(6)), (F(5), F(7))) == (F(0), F(1))
    assert physically_admissible_unsupported((F(1), F(2)), (F(3), F(4))) is None
    assert physically_admissible_unsupported((F(-5), F(-2)), (F(-9), F(-6))) is None
    with pytest.raises(ValueError, match="semidefinite"):
        unsupported_variance(F(4), F(1), F(3))
    with pytest.raises(ValueError, match="ordered"):
        unsupported_support((F(2), F(1)), (F(0), F(1)))


def test_absolute_error_threshold_has_the_declared_tolerance() -> None:
    delta, decay, tolerance = F(1), F(1, 10), F(5)
    threshold = sufficient_remaining_for_age_error(delta, decay, tolerance)
    assert threshold == 3
    assert log(float(threshold / (threshold - delta))) / float(decay) < 5
    with pytest.raises(ValueError, match="positive"):
        sufficient_remaining_for_age_error(F(0), decay, tolerance)
