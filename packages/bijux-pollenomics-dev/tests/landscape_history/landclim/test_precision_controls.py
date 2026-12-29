"""Exact fixtures expose cancellation, percent conversion and binary margins."""

from fractions import Fraction
from math import fsum

from bijux_pollenomics_dev.landscape_history.landclim.precision_controls import (
    _left_to_right_binary_sum,
    numerical_controls,
)


def test_left_to_right_control_retains_order_and_separate_compensation() -> None:
    small = 2.0**-53
    terms = (1.0, small, -1.0)
    reordered = (1.0, -1.0, small)
    exact = sum((Fraction.from_float(term) for term in terms), Fraction())
    assert _left_to_right_binary_sum(terms) == 0.0
    assert Fraction.from_float(_left_to_right_binary_sum(reordered)) == exact
    assert Fraction.from_float(fsum(terms)) == exact
    assert Fraction.from_float(fsum(reordered)) == exact


def test_three_term_percent_control_preserves_exact_positive_margin() -> None:
    record = numerical_controls()
    contrast = record["three_term_contrast"]
    oracle = Fraction(1, 2**53)
    assert Fraction(contrast["exact_percentage_points"]) == oracle
    assert Fraction(contrast["captured_binary_input_oracle"]) == oracle
    assert contrast["input_conversion_error_pp"] == "0"
    assert contrast["naive_result_pp"] == "0"
    assert Fraction(contrast["naive_actual_error_pp"]) == oracle
    assert Fraction(contrast["compensated_result_pp"]) == oracle
    assert contrast["exact_above_margin"] and contrast["compensated_above_margin"]
    assert not contrast["naive_above_margin"]
    assert "shared baseline" in contrast["dependence"]


def test_input_rounding_and_existing_partition_check_have_separate_scopes() -> None:
    record = numerical_controls()
    adjacent = record["adjacent_rounding_control"]
    assert Fraction(adjacent["exact_input"]) - Fraction(
        adjacent["captured_binary_input"]
    ) == Fraction(1, 2**53)
    assert adjacent["binary_residual"] == "0"
    assert record["operational_partition"]["checker_passed"] is True
    assert record["operational_partition"]["cereal_share_non_tree_percent"] == 100
    assert record["empirical_three_source_classification"]["status"] == "unavailable"
    assert not record["probabilistic_error_or_field_accuracy_claim"]
