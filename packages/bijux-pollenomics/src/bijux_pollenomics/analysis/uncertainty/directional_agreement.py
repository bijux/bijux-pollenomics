"""Separate modeled, pollen and scenario directions on declared paired support."""

from fractions import Fraction
from typing import Literal

Direction = Literal["increase", "decrease", "unchanged", "unavailable"]


def direction(pair: tuple[Fraction | None, Fraction | None]) -> Direction:
    """Return within-axis direction; unknown endpoints remain unavailable."""
    if not isinstance(pair, tuple) or len(pair) != 2:
        raise ValueError("two period endpoints are required")
    for value in pair:
        if value is not None and (type(value) is not Fraction or not 0 <= value <= 1):
            raise ValueError("fractions must be exact and within [0,1]")
    before, after = pair
    if before is None or after is None:
        return "unavailable"
    if after > before:
        return "increase"
    if after < before:
        return "decrease"
    return "unchanged"


def compare(
    pollen: tuple[Fraction | None, Fraction | None],
    modeled_cover: tuple[Fraction | None, Fraction | None],
    scenario_cropland: tuple[Fraction | None, Fraction | None],
    *,
    matched_support: bool,
) -> tuple[Direction, Direction, Direction]:
    """Report three directions without subtracting quantities across axes."""
    if type(matched_support) is not bool or not matched_support:
        raise ValueError("independently qualified matched support is required")
    return direction(pollen), direction(modeled_cover), direction(scenario_cropland)
