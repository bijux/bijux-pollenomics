"""Conserve sample count mass under a supplied chronology-specific allocation."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class WindowMass:
    """A taxon's exact mass in a named window or residual support bucket."""

    bucket: str
    mass: Fraction


@dataclass(frozen=True)
class SampleMass:
    """An allocation tied to one sample, taxon and chronology realization."""

    sample: str
    taxon: str
    realization: str
    allocations: tuple[WindowMass, ...]


def allocate_mass(
    *,
    sample: str,
    taxon: str,
    realization: str,
    count: int,
    weights: tuple[tuple[str, Fraction], ...],
    window_ids: tuple[str, ...],
) -> SampleMass:
    """Allocate admitted sample mass to declared windows and outside or unresolved buckets.

    Window identities and weights are supplied by the caller; this validates
    conservation, not the chronology, weights, or mutual exclusivity of windows.
    A sample excluded before allocation must instead be recorded in its own ledger.
    """
    if not isinstance(weights, tuple) or not isinstance(window_ids, tuple):
        raise ValueError("window identities and weights must be tuples")
    identifiers = (sample, taxon, realization, *window_ids)
    if any(type(x) is not str or not x or x != x.strip() for x in identifiers):
        raise ValueError("sample, taxon, realization and window identities required")
    if type(count) is not int or count < 0:
        raise ValueError("count must be a nonnegative integer")
    if len(set(window_ids)) != len(window_ids) or set(window_ids) & {
        "unresolved",
        "outside",
    }:
        raise ValueError(
            "window identities must be unique and distinct from residual buckets"
        )
    if not weights or any(
        type(name) is not str
        or name not in (*window_ids, "unresolved", "outside")
        or type(weight) is not Fraction
        or weight < 0
        for name, weight in weights
    ):
        raise ValueError(
            "weights require declared buckets and nonnegative exact fractions"
        )
    names = tuple(name for name, _ in weights)
    if len(set(names)) != len(names) or sum((x for _, x in weights), Fraction()) != 1:
        raise ValueError(
            "each bucket must be unique and weights must sum exactly to one"
        )
    return SampleMass(
        sample,
        taxon,
        realization,
        tuple(WindowMass(name, count * weight) for name, weight in weights),
    )
