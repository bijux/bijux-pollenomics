"""Temporal contracts refuse unsupported interpolation and missing points."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics_dev.source_completion.land_use.temporal import (
    annual_label_coverage,
    annual_step_mean,
    bounded_mean,
    bp_to_historical_year,
    historical_year_to_bp,
    linear_mean,
)


def test_native_label_coverage_keeps_points_distinct_from_duration() -> None:
    assert annual_label_coverage(100, 350, 100, 8000).available == 250
    assert annual_label_coverage(7700, 8200, 100, 8000).available == 301
    assert annual_label_coverage(7700, 8200, 100, 8000).status == "partial_labels"
    assert annual_label_coverage(0, 100, 100, 8000).status == "no_labels"
    with pytest.raises(ValueError, match="bounds"):
        annual_label_coverage(350, 100, 100, 8000)


def test_historical_years_have_no_silent_year_zero() -> None:
    assert [historical_year_to_bp(y, "CE") for y in (1849, 1850, 1851, 1950)] == [
        101,
        100,
        99,
        0,
    ]
    assert historical_year_to_bp(1, "BCE") - historical_year_to_bp(1, "CE") == 1
    for year in (1849, 1850, 1851, 1950):
        assert bp_to_historical_year(historical_year_to_bp(year, "CE")) == (year, "CE")
    assert bp_to_historical_year(historical_year_to_bp(1, "BCE")) == (1, "BCE")
    assert 100 not in range(100) and 100 in range(100, 350)
    with pytest.raises(ValueError, match="positive"):
        historical_year_to_bp(0, "CE")


def test_annual_step_and_missing_year_refusal() -> None:
    values = {i: F(3, 5) if i < 50 else F(0) for i in range(250)}
    assert annual_step_mean(values, 0, 250) == F(3, 25)
    values.pop(17)
    with pytest.raises(ValueError, match="missing"):
        annual_step_mean(values, 0, 250)


def test_irregular_linear_ramp_requires_bracketing_and_gap_limit() -> None:
    assert linear_mean([(0, F(0)), (10, F(1))], 0, 10, 10) == F(1, 2)
    assert linear_mean([(0, F(2, 5)), (10, F(2, 5))], 2, 8, 10) == F(2, 5)
    with pytest.raises(ValueError, match="gap"):
        linear_mean([(0, F(0)), (10, F(1))], 0, 10, 9)
    with pytest.raises(ValueError, match="extrapolate"):
        linear_mean([(0, F(0)), (10, F(1))], -1, 10, 10)
    with pytest.raises(ValueError, match="two valid"):
        linear_mean([(0, F(0))], 0, 1, 1)


def test_missing_unit_fraction_bounds_are_conditional() -> None:
    assert bounded_mean(F(20), 80, 100) == (F(1, 5), F(2, 5))
    with pytest.raises(ValueError, match="inconsistent"):
        bounded_mean(F(81), 80, 100)
    with pytest.raises(ValueError, match="inconsistent"):
        bounded_mean(F(0), 0, 0)
