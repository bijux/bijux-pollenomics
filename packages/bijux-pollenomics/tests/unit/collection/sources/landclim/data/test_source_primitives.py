"""LandClim source values retain direction, missingness and finite numbers."""

from collections.abc import Callable

import pytest

from bijux_pollenomics.collection.sources.landclim.sites import (
    parse_coordinate,
    parse_float,
    parse_int,
)


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        ("10.30.00W", -10.5),
        ("-10.30.00W", -10.5),
        ("-10.30.00E", -10.5),
        ("+10.30.00E", 10.5),
        ("10.30.30.5E", 10 + 30 / 60 + 30.5 / 3600),
        ("10.30.00S", -10.5),
    ],
)
def test_source_dms_direction_and_fractional_seconds(
    token: str, expected: float
) -> None:
    assert parse_coordinate(token) == pytest.approx(expected)


@pytest.mark.parametrize("token", ["+10.30.00W", "+10.30.00S", "10..30.00E"])
def test_ambiguous_or_empty_dms_segments_are_refused(token: str) -> None:
    with pytest.raises(ValueError, match="coordinate"):
        parse_coordinate(token)


@pytest.mark.parametrize("token", ["nan", "inf", "-inf", "1e9999"])
@pytest.mark.parametrize("parser", [parse_float, parse_int])
def test_nonfinite_numeric_source_values_are_refused(
    token: str, parser: Callable[[str], float | int | None]
) -> None:
    with pytest.raises(ValueError, match="finite"):
        parser(token)


def test_missing_numeric_values_and_observed_zero_remain_distinct() -> None:
    assert parse_float("") is None
    assert parse_int("No data") is None
    assert parse_float("0") == 0.0
    assert parse_int("0") == 0
