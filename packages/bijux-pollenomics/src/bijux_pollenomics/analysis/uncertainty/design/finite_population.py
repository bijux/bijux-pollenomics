"""Exact finite-design calculations under declared inclusion laws."""

from dataclasses import dataclass
from fractions import Fraction

Q = Fraction


@dataclass(frozen=True)
class Unit:
    """Population identity, area and a fixed bounded response."""

    identity: str
    area: Q
    response: Q


@dataclass(frozen=True)
class Outcome:
    """A possible unordered sample and its probability under the design."""

    members: frozenset[str]
    probability: Q


def horvitz_thompson(
    units: tuple[Unit, ...], outcomes: tuple[Outcome, ...]
) -> tuple[Q, Q, Q]:
    """Return population total, design expectation and exact design variance."""
    if (
        not isinstance(units, tuple)
        or not units
        or not isinstance(outcomes, tuple)
        or not outcomes
    ):
        raise ValueError("nonempty retained population and outcome roster required")
    if any(
        not isinstance(u, Unit)
        or type(u.identity) is not str
        or not u.identity.strip()
        or u.identity != u.identity.strip()
        or type(u.area) is not Q
        or u.area <= 0
        or type(u.response) is not Q
        or not 0 <= u.response <= 1
        for u in units
    ):
        raise ValueError(
            "identified positive-area units and exact cover fractions required"
        )
    names = {u.identity for u in units}
    if len(names) != len(units):
        raise ValueError("duplicate population identities")
    if (
        any(
            not isinstance(o, Outcome)
            or not isinstance(o.members, frozenset)
            or not o.members <= names
            or type(o.probability) is not Q
            or o.probability <= 0
            for o in outcomes
        )
        or sum((o.probability for o in outcomes), Q()) != 1
    ):
        raise ValueError("a normalized exact law on declared sample sets is required")
    if len({o.members for o in outcomes}) != len(outcomes):
        raise ValueError("sample outcomes must be unique")
    inclusion = {
        u.identity: sum(
            (o.probability for o in outcomes if u.identity in o.members), Q()
        )
        for u in units
    }
    if any(p <= 0 for p in inclusion.values()):
        raise ValueError("every target unit needs positive inclusion probability")
    total = sum((u.area * u.response for u in units), Q())
    results = tuple(
        (
            o.probability,
            sum(
                (
                    u.area * u.response / inclusion[u.identity]
                    for u in units
                    if u.identity in o.members
                ),
                Q(),
            ),
        )
        for o in outcomes
    )
    mean = sum((p * value for p, value in results), Q())
    variance = sum((p * (value - mean) ** 2 for p, value in results), Q())
    return total, mean, variance


def two_source_calibration(total: Q, v1: Q, v2: Q) -> tuple[Q, Q, Q]:
    """Unique nonnegative optimum of v1*w1²+v2*w2² with w1+w2=total."""
    if (
        any(type(x) is not Q for x in (total, v1, v2))
        or total < 0
        or v1 <= 0
        or v2 <= 0
    ):
        raise ValueError(
            "exact nonnegative total and strictly positive variances required"
        )
    w1 = total * v2 / (v1 + v2)
    w2 = total * v1 / (v1 + v2)
    return w1, w2, v1 * w1**2 + v2 * w2**2


def transport_mean(target: tuple[tuple[str, Q], ...], conditional: dict[str, Q]) -> Q:
    """Combine declared target stratum weights and selected conditional means."""
    if (
        not isinstance(target, tuple)
        or not target
        or any(
            type(name) is not str
            or not name.strip()
            or name != name.strip()
            or type(weight) is not Q
            or weight <= 0
            for name, weight in target
        )
    ):
        raise ValueError("nonempty uniquely labelled positive target strata required")
    names = [name for name, _ in target]
    if len(set(names)) != len(names) or sum((w for _, w in target), Q()) != 1:
        raise ValueError("target strata must be unique and weights sum to one")
    if set(conditional) != set(names) or any(
        type(v) is not Q or not 0 <= v <= 1 for v in conditional.values()
    ):
        raise ValueError("each target stratum requires an exact selected mean")
    return sum((w * conditional[name] for name, w in target), Q())
