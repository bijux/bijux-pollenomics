"""Exact finite ancestry-contrast bounds under declared contamination states."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Individual:
    """One admitted ancestry fraction, contamination fraction and contaminant."""

    ancestry: Fraction
    contamination: Fraction
    contaminant_frequency: Fraction


@dataclass(frozen=True, slots=True)
class State:
    """A jointly admitted source-frequency pair and two individual states."""

    source_zero: Fraction
    source_one: Fraction
    first: Individual
    second: Individual


@dataclass(frozen=True, slots=True)
class Bounds:
    """Attained contrast extrema and the states that attain them."""

    minimum: Fraction
    maximum: Fraction
    minimum_state: State
    maximum_state: State


def _unit(value: Fraction) -> bool:
    return type(value) is Fraction and 0 <= value <= 1


def observed_frequency(state: State, individual: Individual) -> Fraction:
    """Evaluate p_obs=(1−η)p_ancient+ηp_contaminant exactly."""
    values = (
        state.source_zero,
        state.source_one,
        individual.ancestry,
        individual.contamination,
        individual.contaminant_frequency,
    )
    if any(not _unit(value) for value in values):
        raise ValueError("Frequencies and mixture fractions must lie in [0, 1]")
    ancient = (
        1 - individual.ancestry
    ) * state.source_zero + individual.ancestry * state.source_one
    return (
        1 - individual.contamination
    ) * ancient + individual.contamination * individual.contaminant_frequency


def ancestry_contrast_bounds(
    states: tuple[State, ...],
    observed: tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]],
) -> Bounds | None:
    """Enumerate feasible joint states and bound first-minus-second ancestry.

    The observations are closed intervals in a declared two-dimensional box.
    The state roster is joint: no independent recombination of source or
    contamination parameters is performed. None denotes incompatibility.
    """
    if (
        not states
        or any(
            len(interval) != 2
            or not _unit(interval[0])
            or not _unit(interval[1])
            or interval[0] > interval[1]
            for interval in observed
        )
        or len(observed) != 2
    ):
        raise ValueError(
            "A nonempty joint roster and two observation intervals are required"
        )
    feasible = []
    for state in states:
        frequencies = (
            observed_frequency(state, state.first),
            observed_frequency(state, state.second),
        )
        if all(
            lo <= value <= hi
            for value, (lo, hi) in zip(frequencies, observed, strict=True)
        ):
            feasible.append(state)
    if not feasible:
        return None
    lo = min(feasible, key=lambda state: state.first.ancestry - state.second.ancestry)
    hi = max(feasible, key=lambda state: state.first.ancestry - state.second.ancestry)
    return Bounds(
        lo.first.ancestry - lo.second.ancestry,
        hi.first.ancestry - hi.second.ancestry,
        lo,
        hi,
    )
