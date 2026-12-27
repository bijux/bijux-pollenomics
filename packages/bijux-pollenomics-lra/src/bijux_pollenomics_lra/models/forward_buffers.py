"""Independent immutable binary64 buffers for forward-model evidence."""

from __future__ import annotations

from dataclasses import fields
from fractions import Fraction
from typing import Any, ClassVar, cast

import numpy as np


class ImmutableBufferViews:
    """Expose fresh array views, keeping stored bytes and shape immutable."""

    __slots__ = ("_buffers_sealed",)
    _buffer_fields: ClassVar[frozenset[str]] = frozenset()

    def __getattribute__(self, name: str) -> object:
        value = object.__getattribute__(self, name)
        if name in object.__getattribute__(self, "_buffer_fields"):
            try:
                sealed = object.__getattribute__(self, "_buffers_sealed")
            except AttributeError:
                sealed = False
            if sealed:
                data, shape = value
                return np.frombuffer(data, dtype=float).reshape(shape)
        return value

    def __reduce__(self) -> tuple[type, tuple[Any, ...]]:
        """Revalidate and reseal buffers after copying or pickle round trips."""
        return type(self), tuple(
            getattr(self, field.name) for field in fields(cast(Any, self)) if field.init
        )


def immutable_float_storage(values: np.ndarray) -> tuple[bytes, tuple[int, ...]]:
    """Snapshot a float array, reusing an exactly matching immutable backing."""
    array = np.asarray(values, dtype=float)
    owner: object = array
    while isinstance(owner, np.ndarray) and owner.base is not None:
        owner = owner.base
    if type(owner) is bytes and array.flags.c_contiguous and len(owner) == array.nbytes:
        return owner, array.shape
    return array.tobytes(order="C"), array.shape


def _rounding_bounds(value: float) -> tuple[Fraction, Fraction]:
    """Enclose nonnegative exact values that round to the represented value.

    The checked forward owner refuses positive values that round to zero.
    Closed endpoints conservatively include binary64 midpoint ties.
    """
    exact = Fraction.from_float(value)
    if value == 0:
        return exact, exact
    previous = Fraction.from_float(float(np.nextafter(value, -np.inf)))
    with np.errstate(over="ignore"):
        next_value = float(np.nextafter(value, np.inf))
    following = (
        Fraction.from_float(next_value)
        if np.isfinite(next_value)
        else exact + (exact - previous)
    )
    return (previous + exact) / 2, (exact + following) / 2


def checked_two_taxon_coherent(
    pollen: np.ndarray, local: np.ndarray, regional: np.ndarray, total: np.ndarray
) -> bool:
    """Check whether separately rounded exact two-taxon components can agree."""
    if pollen.size != 2:
        return False
    bounds = []
    for index in range(2):
        low_local, high_local = _rounding_bounds(float(local[index]))
        low_total, high_total = _rounding_bounds(float(total[index]))
        exact_regional = Fraction.from_float(float(regional[index]))
        low = max(low_total, low_local + exact_regional)
        high = min(high_total, high_local + exact_regional)
        if low > high:
            return False
        bounds.append((low, high))
    if sum(item[1] for item in bounds) <= 0:
        return False
    low, high = bounds[0]
    other_low, other_high = bounds[1]
    lower = low / (low + other_high) if low + other_high else Fraction(0)
    upper = high / (high + other_low) if high + other_low else Fraction(1)
    first_low, first_high = _rounding_bounds(float(pollen[0]))
    second_low, second_high = _rounding_bounds(float(pollen[1]))
    # Both rounded percentages must correspond to the same exact fraction.
    return max(lower, first_low, 1 - second_high) <= min(
        upper, first_high, 1 - second_low
    )
