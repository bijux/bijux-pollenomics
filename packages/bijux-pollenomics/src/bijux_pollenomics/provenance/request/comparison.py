"""Preserve JSON primitive kinds when comparing a derived release request."""

from __future__ import annotations

from collections.abc import Mapping
import math
from typing import cast


def matches_derived_value(value: object, expected: object) -> bool:
    """Compare the exact shape and primitive kinds of independently derived data.

    Python numeric equality conflates Boolean, integer and floating fields. This
    check preserves their declared kinds without replacing the writer's field
    validation, manifest readback or either owner's canonical identity policy.
    """
    if isinstance(expected, dict):
        if (
            not isinstance(value, Mapping)
            or any(type(key) is not str for key in value)
            or set(value) != set(expected)
        ):
            return False
        return all(
            matches_derived_value(value[key], item) for key, item in expected.items()
        )
    if isinstance(expected, list):
        return (
            isinstance(value, list)
            and len(value) == len(expected)
            and all(
                matches_derived_value(item, target)
                for item, target in zip(value, expected, strict=True)
            )
        )
    if type(value) is not type(expected):
        return False
    if type(expected) is float:
        number = cast(float, value)
        return (
            math.isfinite(expected)
            and math.isfinite(number)
            and number.hex() == expected.hex()
        )
    return expected is None or (
        type(expected) in (str, bool, int) and value == expected
    )
