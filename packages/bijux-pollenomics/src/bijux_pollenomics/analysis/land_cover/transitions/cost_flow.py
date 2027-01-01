"""Exact primal and dual verification for a bounded minimum-cost flow."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Arc:
    """A uniquely named directed transition with finite capacity and cost."""

    identity: str
    source: str
    target: str
    capacity: Fraction
    cost: Fraction

    def __post_init__(self) -> None:
        if (
            any(
                not isinstance(x, str) or not x or x != x.strip()
                for x in (self.identity, self.source, self.target)
            )
            or self.source == self.target
            or type(self.capacity) is not Fraction
            or self.capacity < 0
            or type(self.cost) is not Fraction
        ):
            raise ValueError("canonical arc names and exact bounded inputs required")


@dataclass(frozen=True)
class CostCertificate:
    """Exact feasible objective pair; equality certifies a global minimum."""

    primal: Fraction
    dual: Fraction

    @property
    def optimal(self) -> bool:
        """Whether the feasible objective bounds coincide exactly."""
        return self.primal == self.dual


def verify(
    supplies: dict[str, Fraction],
    arcs: tuple[Arc, ...],
    flow: dict[str, Fraction],
    potentials: dict[str, Fraction],
    capacity_penalties: dict[str, Fraction],
) -> CostCertificate:
    """Verify primal/dual feasibility on the same finite transition network.

    Positive supply means net outgoing flow. Node potentials are unrestricted;
    nonnegative capacity penalties satisfy p_source-p_target-penalty <= cost.
    """
    if (
        not supplies
        or any(
            not isinstance(k, str) or not k.strip() or type(v) is not Fraction
            for k, v in supplies.items()
        )
        or sum(supplies.values(), Fraction()) != 0
        or set(potentials) != set(supplies)
        or any(type(v) is not Fraction for v in potentials.values())
        or not arcs
        or any(not isinstance(a, Arc) for a in arcs)
    ):
        raise ValueError("a balanced, named finite network is required")
    identities = [a.identity for a in arcs]
    if (
        len(set(identities)) != len(identities)
        or set(flow) != set(identities)
        or set(capacity_penalties) != set(identities)
        or any(
            not isinstance(a.identity, str)
            or not a.identity.strip()
            or a.source not in supplies
            or a.target not in supplies
            or a.source == a.target
            or type(a.capacity) is not Fraction
            or a.capacity < 0
            or type(a.cost) is not Fraction
            or type(flow[a.identity]) is not Fraction
            or not 0 <= flow[a.identity] <= a.capacity
            or type(capacity_penalties[a.identity]) is not Fraction
            or capacity_penalties[a.identity] < 0
            or potentials[a.source]
            - potentials[a.target]
            - capacity_penalties[a.identity]
            > a.cost
            for a in arcs
        )
    ):
        raise ValueError("invalid arc, flow, capacity or dual constraint")
    balance = {node: Fraction() for node in supplies}
    for arc in arcs:
        balance[arc.source] += flow[arc.identity]
        balance[arc.target] -= flow[arc.identity]
    if balance != supplies:
        raise ValueError("flow does not satisfy the stated node margins")
    primal = sum((a.cost * flow[a.identity] for a in arcs), Fraction())
    dual = sum((potentials[k] * b for k, b in supplies.items()), Fraction()) - sum(
        (a.capacity * capacity_penalties[a.identity] for a in arcs), Fraction()
    )
    if dual > primal:
        raise AssertionError("weak duality violated")
    return CostCertificate(primal, dual)


def transport_2x2(
    rows: tuple[Fraction, Fraction],
    columns: tuple[Fraction, Fraction],
    costs: tuple[Fraction, Fraction, Fraction, Fraction],
) -> tuple[tuple[Fraction, Fraction], ...]:
    """Return sharp individual-flow bounds on the exact optimal 2×2 face.

    Results are in row-major order. Flows share one parameter; changing each
    result independently is not a feasible coupling. Unequal totals conflict.
    """
    if (
        not isinstance(rows, tuple)
        or not isinstance(columns, tuple)
        or not isinstance(costs, tuple)
        or len(rows) != 2
        or len(columns) != 2
        or len(costs) != 4
        or any(type(x) is not Fraction for x in (*rows, *columns, *costs))
        or any(x < 0 for x in (*rows, *columns))
        or sum(rows) != sum(columns)
    ):
        raise ValueError("exact nonnegative margins with equal totals are required")
    lo = max(Fraction(0), rows[0] - columns[1], columns[0] - rows[1])
    hi = min(rows[0], columns[0])
    slope = costs[0] - costs[1] - costs[2] + costs[3]
    if slope > 0:
        hi = lo
    elif slope < 0:
        lo = hi
    return (
        (lo, hi),
        (rows[0] - hi, rows[0] - lo),
        (columns[0] - hi, columns[0] - lo),
        (rows[1] - columns[0] + lo, rows[1] - columns[0] + hi),
    )
