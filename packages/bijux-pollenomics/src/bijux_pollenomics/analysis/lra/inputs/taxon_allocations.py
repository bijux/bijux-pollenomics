"""Finite integer witnesses for explicitly ambiguous taxon mappings.

This module does not authenticate a taxonomic crosswalk. Its inputs describe a
synthetic or independently qualified non-overlapping source partition.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import product
import math


@dataclass(frozen=True)
class SourceCategory:
    """Observed native count, its source atoms, and allowed target identities."""

    source_id: str
    count: int
    source_atoms: tuple[str, ...]
    allowed_targets: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.source_id.strip():
            raise ValueError("source category identity must be nonempty")
        if type(self.count) is not int or self.count < 0:
            raise ValueError("source count must be a nonnegative integer")
        for roster in (self.source_atoms, self.allowed_targets):
            if (
                not roster
                or any(not item.strip() for item in roster)
                or len(set(roster)) != len(roster)
            ):
                raise ValueError(
                    "source atoms and target identities must be nonempty and unique"
                )


@dataclass(frozen=True)
class AllocationWitness:
    """Target counts and their source-by-target integer lineage."""

    target_counts: tuple[int, ...]
    source_allocations: tuple[tuple[int, ...], ...]


def _compositions(total: int, parts: int) -> Iterator[tuple[int, ...]]:
    if parts == 1:
        yield (total,)
    else:
        for first in range(total + 1):
            for rest in _compositions(total - first, parts - 1):
                yield (first, *rest)


def enumerate_allocations(
    sources: tuple[SourceCategory, ...],
    targets: tuple[str, ...],
    *,
    target_bounds: tuple[tuple[int, int], ...] | None = None,
) -> tuple[AllocationWitness, ...]:
    """Enumerate all feasible integer splits with exact source conservation.

    Source atoms must be disjoint. Overlapping parent and child counts must be
    reconciled before this function is called; summing them is not permitted.
    Bounds, when supplied, are closed target-count intervals. An empty result
    means no allocation satisfies the declared bounds, not biological absence.
    """
    if not sources or len({source.source_id for source in sources}) != len(sources):
        raise ValueError("source category identities must be nonempty and unique")
    if (
        not targets
        or any(not target.strip() for target in targets)
        or len(set(targets)) != len(targets)
    ):
        raise ValueError("target identities must be nonempty and unique")
    if len(targets) > 32:
        raise ValueError("target axis exceeds the enumeration limit")
    atoms = tuple(atom for source in sources for atom in source.source_atoms)
    if len(set(atoms)) != len(atoms):
        raise ValueError("overlapping source categories require prior reconciliation")
    if any(not set(source.allowed_targets).issubset(targets) for source in sources):
        raise ValueError("source mapping references an undeclared target")
    if target_bounds is not None and (
        len(target_bounds) != len(targets)
        or any(
            type(lower) is not int
            or type(upper) is not int
            or lower < 0
            or upper < lower
            for lower, upper in target_bounds
        )
    ):
        raise ValueError(
            "target bounds must be ordered nonnegative integers on the target axis"
        )
    count = math.prod(
        math.comb(
            source.count + len(source.allowed_targets) - 1,
            len(source.allowed_targets) - 1,
        )
        for source in sources
    )
    if count > 100_000:
        raise ValueError("allocation space exceeds the enumeration limit")
    alternatives = []
    for source in sources:
        source_options = []
        for composition in _compositions(source.count, len(source.allowed_targets)):
            by_target = dict(zip(source.allowed_targets, composition, strict=True))
            source_options.append(tuple(by_target.get(target, 0) for target in targets))
        alternatives.append(source_options)
    result = []
    for rows in product(*alternatives):
        totals = tuple(sum(row[index] for row in rows) for index in range(len(targets)))
        if target_bounds is not None and any(
            not lower <= value <= upper
            for value, (lower, upper) in zip(totals, target_bounds, strict=True)
        ):
            continue
        result.append(AllocationWitness(totals, rows))
    return tuple(result)


def target_extrema(
    witnesses: tuple[AllocationWitness, ...], target_index: int
) -> tuple[AllocationWitness, AllocationWitness]:
    """Return attaining witnesses for a target, refusing an empty feasible set."""
    if (
        not witnesses
        or type(target_index) is not int
        or target_index < 0
        or any(target_index >= len(witness.target_counts) for witness in witnesses)
    ):
        raise ValueError("target extrema require a nonempty compatible witness set")
    return (
        min(witnesses, key=lambda witness: witness.target_counts[target_index]),
        max(witnesses, key=lambda witness: witness.target_counts[target_index]),
    )


def verify_allocation(
    sources: tuple[SourceCategory, ...],
    targets: tuple[str, ...],
    witness: AllocationWitness,
) -> None:
    """Independently check one integer lineage without enumerating allocations."""
    if (
        not sources
        or len({source.source_id for source in sources}) != len(sources)
        or not targets
        or len(set(targets)) != len(targets)
        or any(not target.strip() for target in targets)
    ):
        raise ValueError("source and target identities must be nonempty and unique")
    atoms = tuple(atom for source in sources for atom in source.source_atoms)
    if len(set(atoms)) != len(atoms):
        raise ValueError("overlapping source categories require prior reconciliation")
    if len(witness.source_allocations) != len(sources) or len(
        witness.target_counts
    ) != len(targets):
        raise ValueError("allocation axes do not match source and target rosters")
    if any(type(value) is not int or value < 0 for value in witness.target_counts):
        raise ValueError("target counts must be nonnegative integers")
    totals = [0] * len(targets)
    for source, row in zip(sources, witness.source_allocations, strict=True):
        if len(row) != len(targets) or any(
            type(value) is not int or value < 0 for value in row
        ):
            raise ValueError(
                "source allocations must be nonnegative integers on the target axis"
            )
        if not set(source.allowed_targets).issubset(targets):
            raise ValueError("source mapping references an undeclared target")
        if sum(row) != source.count:
            raise ValueError("source allocation does not conserve the native count")
        for index, (target, value) in enumerate(zip(targets, row, strict=True)):
            if value and target not in source.allowed_targets:
                raise ValueError("allocation uses a disallowed target")
            totals[index] += value
    if tuple(totals) != witness.target_counts:
        raise ValueError("target counts do not match source allocations")
