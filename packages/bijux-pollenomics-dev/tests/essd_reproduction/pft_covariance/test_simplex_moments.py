"""Joint bounded-moment controls that separate PSD from realizability."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics_dev.essd_reproduction.pft_covariance.simplex_moments import (
    bounded_variance,
    nonnegative_second_moments,
    two_component_law,
)


@pytest.mark.parametrize("mean", [F(0), F(1, 5), F(1, 2), F(1)])
@pytest.mark.parametrize("relative", [F(0), F(3, 7), F(1)])
def test_two_component_law_attains_every_represented_variance(
    mean: F, relative: F
) -> None:
    variance = relative * bounded_variance(mean)
    law = two_component_law(mean, variance)
    assert sum(weight for weight, _ in law) == 1
    assert all(weight > 0 and min(x) >= 0 and sum(x) == 1 for weight, x in law)
    means = tuple(sum((w * x[i] for w, x in law), F()) for i in range(2))
    assert means == (mean, 1 - mean)
    covariance = ((variance, -variance), (-variance, variance))
    moments = nonnegative_second_moments(means, covariance)
    assert moments == tuple(
        tuple(sum((w * x[i] * x[j] for w, x in law), F()) for j in range(2))
        for i in range(2)
    )


def test_psd_closed_moments_can_have_negative_joint_raw_moment() -> None:
    # The covariance is (1/8) vvᵀ with v=(1,-1,0), hence PSD and row-closed.
    # Both marginal variances 1/8 are below the bound 2/9.
    zero = F(0)
    variance = F(1, 8)
    covariance = (
        (variance, -variance, zero),
        (-variance, variance, zero),
        (zero, zero, zero),
    )
    assert variance < bounded_variance(F(1, 3))
    with pytest.raises(ValueError, match="nonnegative"):
        nonnegative_second_moments((F(1, 3),) * 3, covariance)
    with pytest.raises(ValueError, match="rows must close"):
        nonnegative_second_moments((F(1, 2),) * 2, ((variance, zero), (zero, variance)))
    with pytest.raises(ValueError, match="cannot be attained"):
        two_component_law(F(1, 2), F(3, 10))
