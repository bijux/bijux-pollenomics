"""Exact reachability and exclusion for a declared constant-source family."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

Interval = tuple[Fraction, Fraction]
Disposition = Literal["excluded", "unresolved"]


@dataclass(frozen=True)
class Reachability:
    """A covered time support, exact outer intervals and their disposition."""

    time_parts: tuple[Interval, ...]
    outer_parts: tuple[Interval, ...]
    observation: Interval
    disposition: Disposition


def _interval(value: Interval, name: str, *, nonnegative: bool = False) -> None:
    if (
        not isinstance(value, tuple)
        or len(value) != 2
        or any(type(item) is not Fraction for item in value)
        or value[0] > value[1]
        or (nonnegative and value[0] < 0)
    ):
        raise ValueError(f"{name} must be an ordered exact interval")


def enclose(
    initial: Interval,
    source: Interval,
    time: Interval,
    observation: Interval,
    *,
    time_parts: tuple[Interval, ...],
    padding: Fraction = Fraction(0),
) -> Reachability:
    """Enclose every solution x(t)=x(0)+source*t, and refuse incomplete partitions."""
    for name, interval in (("initial", initial), ("source", source), ("time", time)):
        _interval(interval, name, nonnegative=True)
    _interval(observation, "observation")
    if type(padding) is not Fraction or padding < 0:
        raise ValueError("padding must be a nonnegative exact fraction")
    if not isinstance(time_parts, tuple) or not time_parts:
        raise ValueError("a retained nonempty partition is required")
    for part in time_parts:
        _interval(part, "time part", nonnegative=True)
    if (
        time_parts[0][0] != time[0]
        or time_parts[-1][1] != time[1]
        or any(
            left[1] != right[0]
            for left, right in zip(time_parts, time_parts[1:], strict=False)
        )
    ):
        raise ValueError("time parts must cover the complete interval in order")
    outer = tuple(
        (initial[0] + source[0] * a - padding, initial[1] + source[1] * b + padding)
        for a, b in time_parts
    )
    excluded = all(hi < observation[0] or lo > observation[1] for lo, hi in outer)
    return Reachability(
        time_parts, outer, observation, "excluded" if excluded else "unresolved"
    )


def witness(
    initial: Interval,
    source: Interval,
    time: Interval,
    observation: Interval,
    *,
    initial_value: Fraction,
    source_value: Fraction,
    sample_time: Fraction,
) -> bool:
    """Check a concrete ODE history; an intersecting outer interval alone is not one."""
    _interval(initial, "initial", nonnegative=True)
    _interval(source, "source", nonnegative=True)
    _interval(time, "time", nonnegative=True)
    _interval(observation, "observation")
    if any(
        type(value) is not Fraction
        for value in (initial_value, source_value, sample_time)
    ):
        raise ValueError("witness values must be exact fractions")
    value = initial_value + source_value * sample_time
    return (
        initial[0] <= initial_value <= initial[1]
        and source[0] <= source_value <= source[1]
        and time[0] <= sample_time <= time[1]
        and observation[0] <= value <= observation[1]
    )
