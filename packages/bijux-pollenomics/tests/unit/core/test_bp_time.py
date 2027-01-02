"""Core BP number admission preserves source spelling and finite values."""

import pytest

from bijux_pollenomics.core.bp_time import (
    build_bp_interval_label,
    parse_bp_window_label,
    parse_numeric_bp_year,
)


@pytest.mark.parametrize(
    "value",
    ["1,2", "1,,234", "12,34", "1,2345", "1_000", "inf", "-inf", "nan", "1e309"],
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


@pytest.mark.parametrize(
    ("sigma", "expected"),
    [
        ("0.4", (999, 1001)),
        ("1.4", (997, 1003)),
        ("0", (1000, 1000)),
        ("30", (940, 1060)),
        (None, None),
        ("bad", None),
        ("-1", None),
        ("inf", None),
    ],
)
def test_uncertainty_is_scaled_before_rounding_and_missing_is_unknown(
    sigma: object, expected: tuple[int, int] | None
) -> None:
    from bijux_pollenomics.core.bp_time import derive_bp_interval_from_mean_and_stddev

    assert derive_bp_interval_from_mean_and_stddev(1000, sigma) == expected


def test_uniform_width_preserves_fractional_and_zero_uncertainty() -> None:
    from bijux_pollenomics.core.bp_time import sqrt_uniform_interval_width

    assert sqrt_uniform_interval_width("0.4") == pytest.approx(0.4 * 12**0.5)
    assert sqrt_uniform_interval_width("1.4") == pytest.approx(1.4 * 12**0.5)
    assert sqrt_uniform_interval_width("0") == 0
    assert sqrt_uniform_interval_width(None) is None
    assert sqrt_uniform_interval_width("-1") is None


def test_source_and_core_refuse_underscore_grouping_consistently() -> None:
    from bijux_pollenomics.adna.species.homo_sapiens_schema import (
        sample_time_input_reason,
        sample_time_interval,
    )
    from bijux_pollenomics.core.bp_time import derive_bp_interval_from_mean_and_stddev

    schema = {"date_mean_bp": "mean", "date_stddev_bp": "sigma"}
    good = {"mean": "1,000", "sigma": "1.4"}
    assert sample_time_interval(good, schema) == (997, 1003)
    assert derive_bp_interval_from_mean_and_stddev(good["mean"], good["sigma"]) == (
        997,
        1003,
    )
    for field, reason in (
        ("mean", "invalid_mean_bp"),
        ("sigma", "invalid_standard_deviation"),
    ):
        row = {**good, field: "1_000"}
        assert sample_time_input_reason(row, schema) == reason
        assert sample_time_interval(row, schema) is None
        assert (
            derive_bp_interval_from_mean_and_stddev(row["mean"], row["sigma"]) is None
        )


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("0 BP", None),
        ("0-0 BP", (0, 0)),
        ("100-0 BP", (0, 100)),
        ("-50--10 BP", (-50, -10)),
        ("-10--50 BP", (-50, -10)),
        ("1,000-2,000 BP", None),
    ],
)
def test_window_labels_have_an_explicit_range_only_grammar(
    label: str, expected: tuple[int, int] | None
) -> None:
    assert parse_bp_window_label(label) == expected
    if expected is not None and expected[0] != expected[1]:
        assert parse_bp_window_label(build_bp_interval_label(*expected)) == expected


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (0, 1, 0),
        (1, 2, 2),
        (-2, -1, -2),
        (-1, 0, 0),
        (10**308, 10**308, 10**308),
        (10**20 + 1, 10**20 + 3, 10**20 + 2),
    ],
)
def test_midpoint_is_exact_without_float_overflow(
    start: int, end: int, expected: int
) -> None:
    from bijux_pollenomics.core.bp_time import (
        mean_bp_year_from_interval,
        midpoint_bp_year,
    )

    assert midpoint_bp_year(start, end) == expected
    assert midpoint_bp_year(end, start) == expected
    assert mean_bp_year_from_interval((start, end)) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("9,007,199,254,740,993", 9007199254740993),
        ("2.5000000000000001", 3),
        ("2.4999999999999999", 2),
        ("-2.5000000000000001", -3),
        ("-2.4999999999999999", -2),
        ("2.5", 2),
        ("3.5", 4),
    ],
)
def test_admitted_decimal_source_is_rounded_without_binary64_loss(
    value: str, expected: int
) -> None:
    assert parse_numeric_bp_year(value) == expected


def test_window_parser_preserves_large_source_endpoints() -> None:
    assert parse_bp_window_label("9007199254740993-9007199254740995 BP") == (
        9007199254740993,
        9007199254740995,
    )
