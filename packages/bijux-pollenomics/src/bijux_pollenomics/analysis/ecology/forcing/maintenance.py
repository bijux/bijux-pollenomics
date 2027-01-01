"""Exact forcing duration and periodic maintenance for a scalar model."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import prod


@dataclass(frozen=True, slots=True)
class Schedule:
    """An initial value, complete actions and final state."""

    initial: Fraction
    actions: tuple[Fraction, ...]
    final: Fraction
    duration: int


def minimum_forcing(
    initial: tuple[Fraction, ...],
    actions: tuple[tuple[Fraction, ...], ...],
    retention: Fraction,
    target: tuple[Fraction, Fraction],
    *,
    max_schedules: int = 100_000,
) -> Schedule | None:
    """Find the exact minimum nonzero duration in a finite linear control family.

    Each period has unit duration and its own declared finite forcing set.
    The initial region is the explicitly represented finite set; this is not
    an optimization over an unrepresented continuum. None means no represented
    schedule reaches the target. A resource refusal is not infeasibility.
    """
    if (
        not initial
        or not actions
        or any(type(x) is not Fraction for x in initial)
        or type(retention) is not Fraction
        or not 0 <= retention <= 1
        or len(target) != 2
        or any(type(x) is not Fraction for x in target)
        or target[0] > target[1]
        or type(max_schedules) is not int
        or max_schedules < 1
        or any(
            not period or any(type(u) is not Fraction or u < 0 for u in period)
            for period in actions
        )
    ):
        raise ValueError(
            "finite rational inputs, nonnegative actions and an ordered target are required"
        )
    if len(initial) * prod(len(period) for period in actions) > max_schedules:
        raise ValueError("search cap precludes an exact optimum")
    best: Schedule | None = None
    for x0 in initial:
        for sequence in product(*actions):
            x = x0
            for forcing in sequence:
                x = retention * x + forcing
            candidate = Schedule(x0, sequence, x, sum(value != 0 for value in sequence))
            if target[0] <= x <= target[1] and (
                best is None or candidate.duration < best.duration
            ):
                best = candidate
    return best


@dataclass(frozen=True, slots=True)
class PeriodicOrbit:
    """A stable periodic trajectory and its long-run nonzero forcing fraction."""

    states: tuple[Fraction, ...]
    duty: Fraction
    minimum_duty: Fraction


def periodic_maintenance(
    retention: Fraction,
    amplitude: Fraction,
    actions: tuple[bool, ...],
    threshold: Fraction,
) -> PeriodicOrbit | None:
    """Return a maintained stable periodic orbit, or None if it crosses threshold.

    The model is x[t+1]=retention*x[t]+amplitude*u[t], with binary forcing
    and 0<=retention<1. For a periodic maintained path the balance identity
    gives duty >= threshold*(1-retention)/amplitude; it is conditional on
    this exact model, not a historical cultivation or causal estimate.
    """
    if (
        type(retention) is not Fraction
        or not 0 <= retention < 1
        or type(amplitude) is not Fraction
        or amplitude <= 0
        or type(threshold) is not Fraction
        or threshold < 0
        or not actions
        or any(type(action) is not bool for action in actions)
    ):
        raise ValueError(
            "a stable rational model and nonempty binary schedule are required"
        )
    n = len(actions)
    start = (
        amplitude
        * sum(
            (retention ** (n - 1 - i) for i, u in enumerate(actions) if u), Fraction()
        )
        / (1 - retention**n)
    )
    x = start
    states = []
    for u in actions:
        states.append(x)
        x = retention * x + amplitude * u
    if x != start:
        raise ArithmeticError("periodic state did not close exactly")
    if min(states) < threshold:
        return None
    return PeriodicOrbit(
        tuple(states),
        Fraction(sum(actions), n),
        threshold * (1 - retention) / amplitude,
    )
