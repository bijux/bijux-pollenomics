"""Exact finite dating-control design under shared nuisance alternatives."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations


@dataclass(frozen=True, slots=True)
class Control:
    """A candidate depth, its cost and declared material availability."""

    identity: str
    depth: Fraction
    cost: Fraction
    available: bool


@dataclass(frozen=True, slots=True)
class Law:
    """One full joint observation distribution under a shared nuisance state."""

    nuisance: str
    outcomes: tuple[tuple[tuple[bool, ...], Fraction], ...]


@dataclass(frozen=True, slots=True)
class Design:
    """A candidate set, cost and worst-case total-variation separation."""

    controls: tuple[str, ...]
    cost: Fraction
    separation: Fraction


def _validate(
    controls: tuple[Control, ...], first: tuple[Law, ...], second: tuple[Law, ...]
) -> None:
    if not controls or len(controls) > 16 or not first or not second:
        raise ValueError(
            "nonempty bounded candidate and hypothesis families are required"
        )
    if any(
        not isinstance(c.identity, str)
        or not c.identity
        or c.identity != c.identity.strip()
        or type(c.depth) is not Fraction
        or type(c.cost) is not Fraction
        or c.cost < 0
        or type(c.available) is not bool
        for c in controls
    ):
        raise ValueError(
            "controls require literal identities, exact depths and nonnegative costs"
        )
    if len({c.identity for c in controls}) != len(controls):
        raise ValueError("control identities must be distinct")
    for law in (*first, *second):
        if (
            not isinstance(law.nuisance, str)
            or not law.nuisance
            or law.nuisance != law.nuisance.strip()
            or not law.outcomes
        ):
            raise ValueError(
                "each observation law requires a named shared nuisance state"
            )
        for outcome, mass in law.outcomes:
            if (
                type(outcome) is not tuple
                or len(outcome) != len(controls)
                or any(type(v) is not bool for v in outcome)
                or type(mass) is not Fraction
                or mass < 0
            ):
                raise ValueError("observation outcomes and masses are invalid")
        if (
            len({outcome for outcome, _ in law.outcomes}) != len(law.outcomes)
            or sum((mass for _, mass in law.outcomes), Fraction()) != 1
        ):
            raise ValueError(
                "joint observation probabilities must be unique and sum to one"
            )
    if {law.nuisance for law in first} != {law.nuisance for law in second}:
        raise ValueError(
            "hypotheses must represent the same declared nuisance alternatives"
        )


def _projection(law: Law, indices: tuple[int, ...]) -> dict[tuple[bool, ...], Fraction]:
    result: dict[tuple[bool, ...], Fraction] = {}
    for outcome, mass in law.outcomes:
        key = tuple(outcome[i] for i in indices)
        result[key] = result.get(key, Fraction()) + mass
    return result


def _separation(
    first: tuple[Law, ...], second: tuple[Law, ...], indices: tuple[int, ...]
) -> Fraction:
    distances = []
    for a in first:
        p = _projection(a, indices)
        for b in second:
            if a.nuisance != b.nuisance:
                continue
            q = _projection(b, indices)
            distances.append(
                sum(
                    (
                        abs(p.get(k, Fraction()) - q.get(k, Fraction()))
                        for k in p.keys() | q.keys()
                    ),
                    Fraction(),
                )
                / 2
            )
    return min(distances)


def optimize_controls(
    controls: tuple[Control, ...],
    first: tuple[Law, ...],
    second: tuple[Law, ...],
    budget: Fraction,
    required_separation: Fraction,
) -> tuple[tuple[Design, ...], tuple[Design, ...]]:
    """Return budget-optimal and minimum-cost separating designs with ties.

    Every available subset is evaluated exactly. Laws sharing a nuisance label
    represent the same calibration state; all within-label pairings remain
    possible. Material availability is supplied, not inferred from a depth.
    Empty minimum-cost results mean that the specified threshold is infeasible.
    """
    _validate(controls, first, second)
    if (
        type(budget) is not Fraction
        or budget < 0
        or type(required_separation) is not Fraction
        or not 0 <= required_separation <= 1
    ):
        raise ValueError(
            "an exact nonnegative budget and threshold in [0,1] are required"
        )
    available = tuple(i for i, control in enumerate(controls) if control.available)
    designs = []
    for size in range(len(available) + 1):
        for indices in combinations(available, size):
            cost = sum((controls[i].cost for i in indices), Fraction())
            designs.append(
                Design(
                    tuple(controls[i].identity for i in indices),
                    cost,
                    _separation(first, second, indices),
                )
            )
    affordable = tuple(d for d in designs if d.cost <= budget)
    best = max(d.separation for d in affordable)
    budget_optima = tuple(d for d in affordable if d.separation == best)
    separating = tuple(d for d in designs if d.separation >= required_separation)
    if not separating:
        return budget_optima, ()
    least_cost = min(d.cost for d in separating)
    return budget_optima, tuple(d for d in separating if d.cost == least_cost)


def thresholded_age_law(
    nuisance: str,
    ages: tuple[Fraction, ...],
    cutoffs: tuple[Fraction, ...],
    shared_offsets: tuple[tuple[Fraction, Fraction], ...],
) -> Law:
    """Produce a joint threshold law from ages and one shared calibration offset.

    Every pair is an offset and its probability, and the same selected offset
    affects all depths. Thresholding is a declared synthetic observation law;
    it is not a radiocarbon calibration or an observed material date.
    """
    if (
        not isinstance(nuisance, str)
        or not nuisance
        or nuisance != nuisance.strip()
        or not ages
        or len(ages) != len(cutoffs)
        or any(type(x) is not Fraction for x in (*ages, *cutoffs))
        or not shared_offsets
        or any(
            type(offset) is not Fraction or type(mass) is not Fraction or mass < 0
            for offset, mass in shared_offsets
        )
        or sum((mass for _, mass in shared_offsets), Fraction()) != 1
    ):
        raise ValueError(
            "exact ages, cutoffs and a normalized shared-offset law are required"
        )
    outcomes: dict[tuple[bool, ...], Fraction] = {}
    for offset, mass in shared_offsets:
        observation = tuple(
            age + offset >= cutoff for age, cutoff in zip(ages, cutoffs, strict=True)
        )
        outcomes[observation] = outcomes.get(observation, Fraction()) + mass
    return Law(nuisance, tuple(sorted(outcomes.items())))
