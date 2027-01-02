"""Conditional shared-error and exact finite prior controls."""

from fractions import Fraction as Q
import math

import pytest

from bijux_pollenomics.analysis.chronology.shared_calibration import (
    compare_priors,
    cross_core_difference_variance,
    exponential_calibration_covariance,
    gaussian_controls,
    rate_duration_event_bounds,
    slow_rate_posterior_bounds,
)


def test_shared_gaussian_covariance_and_two_age_dependent_controls() -> None:
    # At a fixed pair of ages the independent 1 and 4 measurement variances
    # are added to the supplied joint Gaussian calibration covariance.
    result = gaussian_controls((1, 2), (0, 0), ((1, 0.5), (0.5, 1)), (1, 4))
    assert result.covariance == ((2.0, 0.5), (0.5, 5.0))
    determinant = 2 * 5 - 0.5**2
    quadratic = (5 - 2 * 0.5 * 2 + 2 * 4) / determinant
    assert result.log_likelihood == pytest.approx(
        -math.log(2 * math.pi) - (math.log(determinant) + quadratic) / 2
    )
    changed = gaussian_controls((1, 2), (0, 0), ((1, 0), (0, 1)), (1, 4))
    assert changed.covariance != result.covariance
    assert changed.log_likelihood != result.log_likelihood


def test_calibration_covariance_depends_on_candidate_age_separation() -> None:
    near = exponential_calibration_covariance((100, 101), variance=4, length_scale=5)
    far = exponential_calibration_covariance((100, 110), variance=4, length_scale=5)
    assert near[0][0] == far[0][0] == 4
    assert near[0][1] == pytest.approx(4 * math.exp(-1 / 5))
    assert 0 < far[0][1] < near[0][1]
    with pytest.raises(ValueError):
        exponential_calibration_covariance((100, 101), variance=4, length_scale=0)


@pytest.mark.parametrize(
    "covariance,variances",
    [
        (((1, 2), (0, 1)), (1, 1)),
        (((1, 2), (2, 1)), (1, 1)),
        (((1, 0), (0, 1)), (1, 0)),
    ],
)
def test_invalid_covariance_or_measurement_is_refused(
    covariance: object, variances: object
) -> None:
    with pytest.raises(ValueError):
        gaussian_controls((0, 0), (0, 0), covariance, variances)  # type: ignore[arg-type]


def test_cross_core_difference_shared_error_cancels_or_remains() -> None:
    assert cross_core_difference_variance(Q(1), Q(1), Q(9), Q(4), Q(5)) == 9
    assert cross_core_difference_variance(Q(2), Q(1), Q(9), Q(4), Q(5)) == 18
    # Treating the same calibration offset as two independent offsets would
    # instead give 4 + 5 + 9 + 9; it is not this model's contrast variance.
    assert 4 + 5 + 9 + 9 == 27
    assert cross_core_difference_variance(Q(1), Q(1), None, Q(4), Q(5)) is None
    with pytest.raises(ValueError):
        cross_core_difference_variance(Q(1), Q(1), Q(-1), Q(4), Q(5))


def test_prior_comparison_exact_and_bounds_singular_or_missing_cases() -> None:
    a = (Q(1, 2), Q(1, 2))
    b = (Q(3, 4), Q(1, 4))
    result = compare_priors(a, b, (Q(1, 2), Q(1)))
    assert result.posterior_a == (Q(1, 3), Q(2, 3))
    assert result.posterior_b == (Q(3, 5), Q(2, 5))
    assert result.posterior_total_variation == Q(4, 15)
    assert (
        result.upper_bound == 1
        and result.posterior_total_variation <= result.upper_bound
    )
    singular = compare_priors((Q(1), Q(0)), (Q(0), Q(1)), (Q(1), Q(1)))
    assert singular.prior_total_variation == singular.posterior_total_variation == 1
    assert singular.upper_bound == 1
    zero = compare_priors(a, b, (Q(1), Q(0)))
    assert zero.posterior_total_variation == 0 and zero.upper_bound is None
    with pytest.raises(ValueError, match="positive evidence"):
        compare_priors((Q(0), Q(1)), b, (Q(1), Q(0)))


def test_exact_prior_bound_across_declared_finite_grid() -> None:
    # Independent two-state formula checks the general implementation over
    # the complete 5×5×3×3 synthetic grid, including singular priors.
    for first in range(5):
        for second in range(5):
            p, q = Q(first, 4), Q(second, 4)
            for left in (Q(1, 4), Q(1, 2), Q(1)):
                for right in (Q(1, 4), Q(1, 2), Q(1)):
                    result = compare_priors((p, 1 - p), (q, 1 - q), (left, right))
                    pa = p * left / (p * left + (1 - p) * right)
                    pb = q * left / (q * left + (1 - q) * right)
                    assert result.posterior_total_variation == abs(pa - pb)
                    assert result.upper_bound is not None
                    assert abs(pa - pb) <= result.upper_bound


def test_finite_rate_prior_tail_changes_event_probability_or_is_stable() -> None:
    args = (Q(1, 10), Q(9, 10), Q(3, 4), Q(1, 4))
    assert slow_rate_posterior_bounds(
        *args, event_under_slow=True, event_under_fast=False
    ) == (Q(1, 4), Q(27, 28))
    assert slow_rate_posterior_bounds(
        *args, event_under_slow=True, event_under_fast=True
    ) == (Q(1), Q(1))
    lower, upper = slow_rate_posterior_bounds(
        *args, event_under_slow=True, event_under_fast=False
    )
    for value in range(10, 91):
        t = Q(value, 100)
        direct = 3 * t / (1 + 2 * t)
        assert lower <= direct <= upper
    assert rate_duration_event_bounds(
        Q(1, 10),
        Q(1),
        Q(1),
        Q(5),
        lower_prior=Q(1, 10),
        upper_prior=Q(9, 10),
        slow_likelihood=Q(3, 4),
        fast_likelihood=Q(1, 4),
    ) == (Q(1, 4), Q(27, 28))
    assert rate_duration_event_bounds(
        Q(1, 10),
        Q(1),
        Q(1),
        Q(1),
        lower_prior=Q(1, 10),
        upper_prior=Q(9, 10),
        slow_likelihood=Q(3, 4),
        fast_likelihood=Q(1, 4),
    ) == (Q(1), Q(1))
    with pytest.raises(ValueError):
        slow_rate_posterior_bounds(
            Q(3, 4), Q(1, 4), Q(1), Q(1), event_under_slow=True, event_under_fast=False
        )


def test_synthetic_report_reproduces_declared_units_and_bounds() -> None:
    import json
    import subprocess
    import sys

    from bijux_pollenomics.analysis.chronology.shared_calibration_report import (
        synthetic_report,
    )

    report = synthetic_report()
    assert report["scope"] == "synthetic_model_not_field_validation"
    assert report["candidate_age_units"] == "invented_common_time_units"
    assert report["equal_response_difference_variance"] == Q(9)
    assert report["unequal_response_difference_variance"] == Q(18)
    assert report["low_rate_event_bounds"] == (Q(1, 4), Q(27, 28))
    cli = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics.analysis.chronology.shared_calibration_report",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    serialized = json.loads(cli.stdout)
    assert serialized["model_source_sha256"] == report["model_source_sha256"]
    assert serialized["low_rate_event_bounds"] == ["1/4", "27/28"]
