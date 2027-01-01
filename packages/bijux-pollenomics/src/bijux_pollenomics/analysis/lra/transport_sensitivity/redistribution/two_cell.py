"""Two-cell balanced transport and checked unbalanced primal–dual witnesses."""

from dataclasses import dataclass
from fractions import Fraction

Mass = tuple[Fraction, Fraction]
Plan = tuple[Mass, Mass]


@dataclass(frozen=True)
class Balanced:
    """Exact minimum, attaining coupling and 1-Lipschitz dual potential."""

    cost: Fraction
    plan: Plan
    potential: Mass


@dataclass(frozen=True)
class Scenario:
    """One jointly admitted source and target map pair."""

    identity: str
    source: Mass
    target: Mass


def _mass(value: Mass) -> None:
    if (
        not isinstance(value, tuple)
        or len(value) != 2
        or any(type(v) is not Fraction or v < 0 for v in value)
    ):
        raise ValueError("two nonnegative exact mass entries are required")


def _distance(value: Fraction) -> None:
    if type(value) is not Fraction or value <= 0:
        raise ValueError("a positive exact cell distance is required")


def balanced(source: Mass, target: Mass, distance: Fraction) -> Balanced:
    """Minimize movement cost across two cells for equal nonnegative mass."""
    _mass(source)
    _mass(target)
    _distance(distance)
    if sum(source) != sum(target):
        raise ValueError("balanced transport requires equal source and target mass")
    common_a, common_b = min(source[0], target[0]), min(source[1], target[1])
    ab = source[0] - common_a
    ba = source[1] - common_b
    potential = (distance, Fraction()) if ab else (Fraction(), distance)
    return Balanced(distance * (ab + ba), ((common_a, ab), (ba, common_b)), potential)


def family_bounds(
    scenarios: tuple[Scenario, ...], distance: Fraction
) -> tuple[Fraction, Fraction, tuple[str, ...], tuple[str, ...]]:
    """Exhaust a nonempty finite joint family, preserving paired maps and ties."""
    _distance(distance)
    if not isinstance(scenarios, tuple) or not scenarios:
        raise ValueError("a nonempty finite joint family is required")
    names: set[str] = set()
    costs: list[tuple[str, Fraction]] = []
    common_total: Fraction | None = None
    for scenario in scenarios:
        if (
            not isinstance(scenario, Scenario)
            or type(scenario.identity) is not str
            or not scenario.identity
            or scenario.identity != scenario.identity.strip()
            or scenario.identity in names
        ):
            raise ValueError("unique canonical scenario identities are required")
        names.add(scenario.identity)
        result = balanced(scenario.source, scenario.target, distance)
        total = sum(scenario.source, Fraction())
        if common_total is None:
            common_total = total
        elif total != common_total:
            raise ValueError("a fixed total mass is required across the family")
        costs.append((scenario.identity, result.cost))
    low, high = min(cost for _, cost in costs), max(cost for _, cost in costs)
    return (
        low,
        high,
        tuple(name for name, cost in costs if cost == low),
        tuple(name for name, cost in costs if cost == high),
    )


def grid_enclosure(
    grid_low: Fraction, grid_high: Fraction, mass: Fraction, radius: Fraction
) -> tuple[Fraction, Fraction]:
    """Enclose original extrema when every support point moves at most radius."""
    if (
        any(type(v) is not Fraction for v in (grid_low, grid_high, mass, radius))
        or grid_low < 0
        or grid_high < grid_low
        or mass < 0
        or radius < 0
        or (mass == 0 and grid_high != 0)
    ):
        raise ValueError("ordered nonnegative exact grid bounds and support required")
    error = 2 * mass * radius
    return max(Fraction(), grid_low - error), grid_high + error


def verify_unbalanced(
    source: Mass,
    target: Mass,
    distance: Fraction,
    removal_cost: Fraction,
    creation_cost: Fraction,
    plan: Plan,
    removal: Mass,
    creation: Mass,
    source_dual: Mass,
    target_dual: Mass,
) -> Fraction:
    """Check equality of a finite unbalanced primal and its valid dual.

    Entries of dual potentials may be signed. An invalid certificate is refused,
    not treated as a proof that the transport problem has no solution.
    """
    for value in (source, target, removal, creation):
        _mass(value)
    _distance(distance)
    if any(type(c) is not Fraction or c < 0 for c in (removal_cost, creation_cost)):
        raise ValueError("nonnegative exact creation and removal costs required")
    if not isinstance(plan, tuple) or len(plan) != 2:
        raise ValueError("a two-cell transport plan is required")
    for row in plan:
        _mass(row)
    for potentials in (source_dual, target_dual):
        if (
            not isinstance(potentials, tuple)
            or len(potentials) != 2
            or any(type(v) is not Fraction for v in potentials)
        ):
            raise ValueError("two exact signed dual potentials are required")
    if any(sum(plan[i]) + removal[i] != source[i] for i in range(2)) or any(
        sum(plan[i][j] for i in range(2)) + creation[j] != target[j] for j in range(2)
    ):
        raise ValueError("the primal does not preserve source and target mass")
    if any(u > removal_cost for u in source_dual) or any(
        v > creation_cost for v in target_dual
    ):
        raise ValueError("dual exceeds a creation or removal penalty")
    if any(
        source_dual[i] + target_dual[j] > (Fraction() if i == j else distance)
        for i in range(2)
        for j in range(2)
    ):
        raise ValueError("dual violates a transport constraint")
    primal = (
        distance * (plan[0][1] + plan[1][0])
        + removal_cost * sum(removal)
        + creation_cost * sum(creation)
    )
    dual = sum((source_dual[i] * source[i] for i in range(2)), Fraction()) + sum(
        (target_dual[i] * target[i] for i in range(2)), Fraction()
    )
    if primal != dual:
        raise ValueError(
            "feasible witnesses do not certify equal primal and dual costs"
        )
    return primal
