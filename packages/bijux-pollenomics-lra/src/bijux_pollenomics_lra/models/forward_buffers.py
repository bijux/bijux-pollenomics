"""Independent immutable binary64 buffers for forward-model evidence."""

from __future__ import annotations

from dataclasses import dataclass, fields
from fractions import Fraction
import struct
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


@dataclass(frozen=True, slots=True)
class _Interval:
    lower: Fraction
    upper: Fraction
    lower_closed: bool
    upper_closed: bool


def _rounding_interval(value: float) -> _Interval:
    """Enclose exact nonnegative inputs rounding to value under nearest-even."""
    exact = Fraction.from_float(value)
    if value == 0:
        # The checked producer refuses positive values that round to zero.
        return _Interval(exact, exact, True, True)
    previous = Fraction.from_float(float(np.nextafter(value, -np.inf)))
    with np.errstate(over="ignore"):
        next_value = float(np.nextafter(value, np.inf))
    following = (
        Fraction.from_float(next_value)
        if np.isfinite(next_value)
        else exact + (exact - previous)
    )
    even = struct.unpack(">Q", struct.pack(">d", value))[0] & 1 == 0
    return _Interval((previous + exact) / 2, (exact + following) / 2, even, even)


def _intersect(*intervals: _Interval) -> _Interval | None:
    lower = max(item.lower for item in intervals)
    upper = min(item.upper for item in intervals)
    lower_closed = all(item.lower_closed for item in intervals if item.lower == lower)
    upper_closed = all(item.upper_closed for item in intervals if item.upper == upper)
    if lower > upper or (lower == upper and not (lower_closed and upper_closed)):
        return None
    return _Interval(lower, upper, lower_closed, upper_closed)


def _ratio_interval(first: _Interval, second: _Interval) -> _Interval:
    """Range of x/(x+y) for nonnegative intervals with positive mass."""
    if second.upper == 0:
        lower, lower_closed = Fraction(1), True
    elif first.lower == 0:
        lower, lower_closed = Fraction(0), first.lower_closed
    else:
        lower = first.lower / (first.lower + second.upper)
        lower_closed = first.lower_closed and second.upper_closed
    if first.upper == 0:
        upper, upper_closed = Fraction(0), True
    elif second.lower == 0:
        upper, upper_closed = Fraction(1), second.lower_closed
    else:
        upper = first.upper / (first.upper + second.lower)
        upper_closed = first.upper_closed and second.lower_closed
    return _Interval(lower, upper, lower_closed, upper_closed)


def checked_two_taxon_coherent(
    pollen: np.ndarray, local: np.ndarray, regional: np.ndarray, total: np.ndarray
) -> bool:
    """Check whether separately rounded exact two-taxon components can agree."""
    if pollen.size != 2:
        return False
    bounds = []
    for index in range(2):
        local_interval = _rounding_interval(float(local[index]))
        exact_regional = Fraction.from_float(float(regional[index]))
        total_from_local = _Interval(
            local_interval.lower + exact_regional,
            local_interval.upper + exact_regional,
            local_interval.lower_closed,
            local_interval.upper_closed,
        )
        interval = _intersect(_rounding_interval(float(total[index])), total_from_local)
        if interval is None:
            return False
        bounds.append(interval)
    if bounds[0].upper + bounds[1].upper <= 0:
        return False
    first = _rounding_interval(float(pollen[0]))
    second = _rounding_interval(float(pollen[1]))
    complement = _Interval(
        1 - second.upper, 1 - second.lower, second.upper_closed, second.lower_closed
    )
    return (
        _intersect(_ratio_interval(bounds[0], bounds[1]), first, complement) is not None
    )
