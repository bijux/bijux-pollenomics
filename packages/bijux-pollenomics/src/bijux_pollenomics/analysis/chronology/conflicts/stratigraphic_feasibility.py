"""Finite conditional event chronology with explicit stratigraphic edges."""

from dataclasses import dataclass
from itertools import product
from math import prod


@dataclass(frozen=True, slots=True)
class Event:
    """A source-owned event and its explicitly represented calendar values."""

    identity: str
    ages: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Edge:
    """A declared earlier/later relation, either strict or permitting equal dates."""

    earlier: str
    later: str
    strict: bool
    qualified: bool


@dataclass(frozen=True, slots=True)
class Feasibility:
    """A complete witness or a finite-family incompatibility, plus held edges."""

    witness: tuple[tuple[str, int], ...] | None
    held: tuple[Edge, ...]
    assignments_checked: int


def feasible_events(
    events: tuple[Event, ...], edges: tuple[Edge, ...], *, limit: int = 100_000
) -> Feasibility:
    """Enumerate a finite age family; calendar values increase forward.

    Unqualified edges are reported but not silently treated as observations.
    A missing witness certifies incompatibility only within the supplied finite
    independent domains. It does not establish source or material relationships.
    """
    if not events or type(limit) is not int or limit < 1:
        raise ValueError("nonempty finite events and positive search limit required")
    if any(
        not isinstance(e, Event)
        or not isinstance(e.identity, str)
        or not e.identity
        or e.identity != e.identity.strip()
        or not e.ages
        or any(type(a) is not int for a in e.ages)
        or len(set(e.ages)) != len(e.ages)
        for e in events
    ):
        raise ValueError("each event needs a literal identity and unique integer ages")
    names = [e.identity for e in events]
    if len(set(names)) != len(names):
        raise ValueError("event identities must be unique")
    if any(
        not isinstance(e, Edge)
        or e.earlier not in names
        or e.later not in names
        or type(e.strict) is not bool
        or type(e.qualified) is not bool
        for e in edges
    ):
        raise ValueError("edges require known events and explicit Boolean qualifiers")
    if prod(len(e.ages) for e in events) > limit:
        raise ValueError("search limit precludes a complete certificate")
    active = tuple(e for e in edges if e.qualified)
    held = tuple(e for e in edges if not e.qualified)
    checked = 0
    for values in product(*(e.ages for e in events)):
        checked += 1
        selected = dict(zip(names, values, strict=True))
        if all(
            selected[e.earlier] < selected[e.later]
            if e.strict
            else selected[e.earlier] <= selected[e.later]
            for e in active
        ):
            return Feasibility(tuple(zip(names, values, strict=True)), held, checked)
    return Feasibility(None, held, checked)
