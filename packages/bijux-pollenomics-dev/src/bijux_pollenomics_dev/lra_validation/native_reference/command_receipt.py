"""Validate native command receipt quantities without coercing JSON types."""

from __future__ import annotations

import math


def valid_command_duration(value: object) -> bool:
    """Accept finite nonnegative JSON numbers, keeping booleans distinct."""
    if type(value) is int:
        return value >= 0
    if type(value) is float:
        return math.isfinite(value) and value >= 0
    return False
