"""Enumerate finite ecological state paths compatible with observations."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise, product

MAX_STATES = 32
MAX_HORIZON = 128
MAX_PATHS = 100_000


@dataclass(frozen=True, slots=True)
class Path:
    """A state path and its unnormalized joint probability with observations."""

    states: tuple[str, ...]
    mass: Fraction


def _probabilities(row: tuple[Fraction, ...]) -> bool:
    return (
        bool(row) and all(type(p) is Fraction and p >= 0 for p in row) and sum(row) == 1
    )


def compatible_paths(
    states: tuple[str, ...],
    symbols: tuple[str, ...],
    initial: tuple[Fraction, ...],
    transition: tuple[tuple[Fraction, ...], ...],
    emission: tuple[tuple[Fraction, ...], ...],
    horizon: int,
    observations: tuple[tuple[int, str], ...],
) -> tuple[Path, ...]:
    """Return every positive-mass path for one complete observation schedule.

    A time is a zero-based state index. Measurements at distinct times are
    conditionally independent given the whole path in this declared model.
    Unknown observation times are distinct alternative schedules; the caller
    must not assign them probabilities without a qualified joint time law.
    """
    n = len(states)
    if (
        not n
        or n > MAX_STATES
        or not symbols
        or any(not isinstance(s, str) or not s.strip() for s in (*states, *symbols))
        or len(set(states)) != n
        or len(set(symbols)) != len(symbols)
        or type(horizon) is not int
        or not 1 <= horizon <= MAX_HORIZON
        or len(initial) != n
        or len(transition) != n
        or len(emission) != n
        or not _probabilities(initial)
        or any(len(row) != n or not _probabilities(row) for row in transition)
        or any(len(row) != len(symbols) or not _probabilities(row) for row in emission)
    ):
        raise ValueError("A finite normalized state and emission model is required")
    total = 1
    for _ in range(horizon):
        total *= n
        if total > MAX_PATHS:
            raise ValueError("The complete path enumeration exceeds the resource limit")
    times = [time for time, _ in observations]
    if (
        any(type(time) is not int or not 0 <= time < horizon for time in times)
        or len(set(times)) != len(times)
        or any(symbol not in symbols for _, symbol in observations)
    ):
        raise ValueError(
            "Observations require distinct in-domain times and known symbols"
        )
    result = []
    for path in product(range(n), repeat=horizon):
        mass = initial[path[0]]
        for before, after in pairwise(path):
            mass *= transition[before][after]
        for time, symbol in observations:
            mass *= emission[path[time]][symbols.index(symbol)]
        if mass:
            result.append(Path(tuple(states[index] for index in path), mass))
    return tuple(result)
