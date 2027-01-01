"""Conditional exact ascertainment controls; no historical prevalence inferred."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.detection.selection_bounds import (
    PrevalenceBounds,
    calibration_bounds,
    selection_odds_bounds,
)


def test_selection_odds_preserve_boundary_cases_and_attained_extrema() -> None:
    assert selection_odds_bounds(F(1, 2), F(1, 2), F(2)) == PrevalenceBounds(
        F(1, 3), F(2, 3)
    )
    assert selection_odds_bounds(F(0), F(1, 2), F(2)) == PrevalenceBounds(F(0), F(0))
    assert selection_odds_bounds(F(1), F(1, 2), F(2)) == PrevalenceBounds(F(1), F(1))
    with pytest.raises(ValueError, match="positive finite"):
        selection_odds_bounds(F(1, 2), F(0), F(1))


def test_joint_calibration_keeps_uninformative_and_infeasible_cases_distinct() -> None:
    assert calibration_bounds(
        F(1, 2), ((F(1), F(1)), (F(3, 4), F(3, 4)))
    ) == PrevalenceBounds(F(1, 2), F(1, 2))
    # An anticorrelated test has a negative inversion denominator, still valid.
    assert calibration_bounds(F(3, 4), ((F(0), F(0)),)) == PrevalenceBounds(
        F(1, 4), F(1, 4)
    )
    # s+c=1 and q=1-c admits every prevalence, rather than division by zero.
    assert calibration_bounds(F(1, 2), ((F(1, 2), F(1, 2)),)) == PrevalenceBounds(
        F(0), F(1)
    )
    with pytest.raises(ValueError, match="no joint calibration"):
        calibration_bounds(F(1, 4), ((F(1, 2), F(1, 2)),))
    with pytest.raises(ValueError, match="joint calibration"):
        calibration_bounds(F(1, 4), ())


def test_unconditional_detection_differs_from_selection_and_zero_efficiency() -> None:
    from bijux_pollenomics.analysis.lra.observation.detection.selection_bounds import (
        detection_bounds,
    )

    assert detection_bounds(F(1, 5), F(1, 2), F(1)) == PrevalenceBounds(
        F(1, 5), F(2, 5)
    )
    assert detection_bounds(F(0), F(0), F(1)) == PrevalenceBounds(F(0), F(1))
    assert detection_bounds(F(0), F(1, 2), F(1)) == PrevalenceBounds(F(0), F(0))
    with pytest.raises(ValueError, match="incompatible"):
        detection_bounds(F(3, 4), F(0), F(1, 2))
