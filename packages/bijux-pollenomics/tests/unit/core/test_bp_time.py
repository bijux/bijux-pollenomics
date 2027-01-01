"""Core BP number admission preserves source spelling and finite values."""

import pytest

from bijux_pollenomics.core.bp_time import parse_numeric_bp_year


@pytest.mark.parametrize(
    "value", ["1,2", "1,,234", "12,34", "1,2345", "inf", "-inf", "nan", "1e309"]
)
def test_invalid_grouping_and_nonfinite_values_are_refused(value: str) -> None:
    assert parse_numeric_bp_year(value) is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [("1,234", 1234), ("-1,234.5", -1234), ("0", 0), ("-50", -50), ("1.2e3", 1200)],
)
def test_valid_finite_numeric_values_remain_supported(
    value: str, expected: int
) -> None:
    assert parse_numeric_bp_year(value) == expected
