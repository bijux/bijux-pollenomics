"""Exact finite hidden-state observation laws for declared synthetic models."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import product


@dataclass(frozen=True)
class HiddenModel:
    """Labelled hidden states, exact initial and transition laws, and emissions.

    Each emission is a Bernoulli detection probability conditional on the
    current state. Annual emissions are conditionally independent given the
    complete hidden path. Labels are model identities, not source identities.
    """

    states: tuple[str, ...]
    initial: tuple[Fraction, ...]
    transition: tuple[tuple[Fraction, ...], ...]
    emission: tuple[Fraction, ...]

    def __post_init__(self) -> None:
        if (
            type(self.states) is not tuple
            or type(self.initial) is not tuple
            or type(self.transition) is not tuple
            or type(self.emission) is not tuple
            or any(type(row) is not tuple for row in self.transition)
            or any(type(s) is not str for s in self.states)
        ):
            raise ValueError("Require immutable labelled probability axes")
        n = len(self.states)
        if (
            not 1 <= n <= 4
            or len(set(self.states)) != n
            or any(
                not isinstance(s, str) or not s or s != s.strip() for s in self.states
            )
            or len(self.initial) != n
            or len(self.transition) != n
            or any(len(row) != n for row in self.transition)
            or len(self.emission) != n
        ):
            raise ValueError("Require unique labelled states and matching axes")
        probabilities = (
            *self.initial,
            *self.emission,
            *(p for row in self.transition for p in row),
        )
        if any(type(p) is not Fraction or not 0 <= p <= 1 for p in probabilities):
            raise ValueError("Require exact probabilities in [0, 1]")
        if sum(self.initial) != 1 or any(sum(row) != 1 for row in self.transition):
            raise ValueError("Initial and transition probabilities must sum to one")


@dataclass(frozen=True)
class HiddenSummary:
    """Complete aggregate-count distribution and expected state occupation."""

    aggregate_law: tuple[Fraction, ...]
    occupancy: tuple[Fraction, ...]
    transitions: tuple[tuple[Fraction, ...], ...]


def summarize(model: HiddenModel, horizon: int) -> HiddenSummary:
    """Enumerate every hidden path and binary observation over a finite horizon.

    The aggregation is the number of detections over all represented years.
    Occupation and transitions are expected counts, not observed histories.
    Caps prevent a partial enumeration from being mistaken for a certificate.
    """
    if type(horizon) is not int or not 1 <= horizon <= 7:
        raise ValueError("Require an integer horizon between 1 and 7")
    n = len(model.states)
    law = [Fraction(0)] * (horizon + 1)
    occupancy = [Fraction(0)] * n
    transitions = [[Fraction(0)] * n for _ in range(n)]
    for path in product(range(n), repeat=horizon):
        probability = model.initial[path[0]]
        for left, right in zip(path, path[1:], strict=False):
            probability *= model.transition[left][right]
        for state in path:
            occupancy[state] += probability
        for left, right in zip(path, path[1:], strict=False):
            transitions[left][right] += probability
        mass = [Fraction(1)]
        for state in path:
            p = model.emission[state]
            next_mass = [Fraction(0)] * (len(mass) + 1)
            for count, value in enumerate(mass):
                next_mass[count] += value * (1 - p)
                next_mass[count + 1] += value * p
            mass = next_mass
        for count, value in enumerate(mass):
            law[count] += probability * value
    if sum(law) != 1:
        raise AssertionError("Aggregate probability was not conserved")
    return HiddenSummary(tuple(law), tuple(occupancy), tuple(map(tuple, transitions)))


@dataclass(frozen=True)
class ObservationalClass:
    """Candidates with the same full aggregate law and their identified targets."""

    candidates: tuple[int, ...]
    aggregate_law: tuple[Fraction, ...]
    occupancy_identified: bool
    transition_counts_identified: bool
    transition_matrix_identified: bool


def identify(
    models: tuple[HiddenModel, ...], horizon: int
) -> tuple[ObservationalClass, ...]:
    """Characterize identifiability within a finite, explicitly labelled family.

    Expected state-occupancy, directed-transition counts and labelled transition
    matrices are compared. Equality is exact in the aggregate-count distribution.
    Results do not extend to unenumerated models or establish source labels.
    """
    if not models or any(m.states != models[0].states for m in models):
        raise ValueError("Require a nonempty family with identical labelled state axes")
    summaries = tuple(summarize(m, horizon) for m in models)
    groups: dict[tuple[Fraction, ...], list[int]] = {}
    for i, summary in enumerate(summaries):
        groups.setdefault(summary.aggregate_law, []).append(i)
    return tuple(
        ObservationalClass(
            tuple(indices),
            law,
            len({summaries[i].occupancy for i in indices}) == 1,
            len({summaries[i].transitions for i in indices}) == 1,
            len({models[i].transition for i in indices}) == 1,
        )
        for law, indices in groups.items()
    )
