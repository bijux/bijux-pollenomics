"""Rational primal/dual controls for correlated deterministic error."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.ellipsoidal_contrast import (
    axis_excludes_box,
    direction_from_joint_support,
    lower_certificate,
)


def test_correlations_change_sharp_contrast_extrema() -> None:
    center, radius = (Q(1, 2), Q(1, 2)), Q(1, 4)
    weak = lower_certificate(center, Q(1, 2), radius, (Q(3, 8), Q(5, 8)))
    strong = lower_certificate(center, Q(7, 8), radius, (Q(7, 16), Q(9, 16)))
    assert weak.candidate == weak.lower == -Q(1, 4) and weak.sharp
    assert strong.candidate == strong.lower == -Q(1, 8) and strong.sharp
    upper = lower_certificate(center, Q(1, 2), radius, (Q(5, 8), Q(3, 8)))
    assert upper.candidate == Q(1, 4) and not upper.sharp


def test_infeasible_singular_zero_and_nonsharp_controls() -> None:
    assert axis_excludes_box((Q(2), Q(2)), Q(0), Q(1, 4))
    assert not axis_excludes_box((Q(0), Q(1)), Q(1, 2), Q(1, 4))
    bounded = lower_certificate((Q(0), Q(1)), Q(1, 2), Q(1, 4), (Q(0), Q(1)))
    assert (bounded.lower, bounded.candidate, bounded.sharp) == (-Q(5, 4), -Q(1), False)
    zero = lower_certificate((Q(1, 2), Q(1, 2)), Q(1, 2), Q(0), (Q(1, 2), Q(1, 2)))
    assert zero.sharp and zero.lower == 0
    assert lower_certificate((Q(1, 2), Q(1, 2)), Q(0), Q(0), (Q(1, 2), Q(1, 2))).sharp
    with pytest.raises(ValueError, match="positive-definite"):
        lower_certificate((Q(1, 2), Q(1, 2)), Q(1), Q(1, 4), (Q(1, 2), Q(1, 2)))
    with pytest.raises(ValueError, match="outside"):
        lower_certificate((Q(1, 2), Q(1, 2)), Q(1, 2), Q(1, 4), (Q(0), Q(1)))
    with pytest.raises(ValueError, match="square root"):
        lower_certificate((Q(1, 2), Q(1, 2)), Q(0), Q(1, 4), (Q(1, 2), Q(1, 2)))


def test_direction_uses_nonempty_joint_support_not_separate_ranges() -> None:
    positive = (Q(3, 4), Q(1, 4))
    assert (
        direction_from_joint_support(positive, Q(7, 8), Q(1, 4), positive) == "positive"
    )
    assert (
        direction_from_joint_support(positive[::-1], Q(7, 8), Q(1, 4), positive[::-1])
        == "negative"
    )
    equal = (Q(1, 2), Q(1, 2))
    assert direction_from_joint_support(equal, Q(1, 2), Q(1, 4), equal) == "unresolved"
    assert direction_from_joint_support(equal, Q(1, 2), Q(0), equal) == "unresolved"
    with pytest.raises(ValueError, match="outside"):
        direction_from_joint_support(equal, Q(1, 2), Q(1, 4), (Q(0), Q(1)))
