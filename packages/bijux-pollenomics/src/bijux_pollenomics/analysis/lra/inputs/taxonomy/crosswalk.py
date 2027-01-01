"""Versioned source-name crosswalks over a declared hierarchy."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass

from .relations import Hierarchy, Relation, RelationKind


@dataclass(frozen=True, slots=True)
class CrosswalkEntry:
    """A source name, asserted relation and possible hierarchy identities."""

    source_name: str
    relation: RelationKind
    targets: tuple[str, ...]

    def __post_init__(self) -> None:
        if type(self.source_name) is not str or not self.source_name.strip():
            raise ValueError("Crosswalk source name must be nonempty")
        if not isinstance(self.relation, RelationKind):
            raise ValueError("Crosswalk relation kind must be explicit")
        if (
            type(self.targets) is not tuple
            or any(
                type(target) is not str or not target.strip() for target in self.targets
            )
            or len(set(self.targets)) != len(self.targets)
        ):
            raise ValueError("Crosswalk targets must be distinct and nonempty")


@dataclass(frozen=True, slots=True)
class Crosswalk:
    """Versioned source assertions; they do not authenticate themselves."""

    source: str
    version: str
    hierarchy_source: str
    hierarchy_version: str
    hierarchy_sha256: str
    entries: tuple[CrosswalkEntry, ...]

    def __post_init__(self) -> None:
        if (
            type(self.source) is not str
            or not self.source.strip()
            or type(self.version) is not str
            or not self.version.strip()
            or type(self.hierarchy_source) is not str
            or not self.hierarchy_source.strip()
            or type(self.hierarchy_version) is not str
            or not self.hierarchy_version.strip()
            or type(self.hierarchy_sha256) is not str
            or len(self.hierarchy_sha256) != 64
            or any(char not in "0123456789abcdef" for char in self.hierarchy_sha256)
            or type(self.entries) is not tuple
            or any(type(entry) is not CrosswalkEntry for entry in self.entries)
        ):
            raise ValueError("Crosswalk requires a source and version")
        names = [entry.source_name for entry in self.entries]
        if len(names) != len(set(names)):
            raise ValueError("Crosswalk source names must be distinct")


@dataclass(frozen=True, slots=True)
class CrosswalkResult:
    """Counted category support and unresolved names retain source lineage."""

    source: str
    crosswalk_version: str
    hierarchy_source: str
    hierarchy_version: str
    hierarchy_sha256: str
    hierarchy_relations: tuple[Relation, ...]
    hierarchy_categories: tuple[tuple[str, str], ...]
    category_counts: tuple[tuple[str, int], ...]
    unresolved_count: int
    lineage: tuple[
        tuple[str, int, str | None, tuple[str, ...], tuple[str, ...], str], ...
    ]


def evaluate_crosswalk(
    hierarchy: Hierarchy, crosswalk: Crosswalk, observations: Mapping[str, int]
) -> CrosswalkResult:
    """Account for counts without promoting similarity into taxon identity.

    Exact identity or directed inclusion may resolve a category only when every
    possible target supports the same single universal category. Similarity,
    ecological association, absent targets and conflicts remain unresolved.
    """
    if any(
        not isinstance(name, str)
        or not name.strip()
        or type(count) is not int
        or count < 0
        for name, count in observations.items()
    ):
        raise ValueError("Observations require nonnegative integer source counts")
    if (crosswalk.hierarchy_source, crosswalk.hierarchy_version) != (
        hierarchy.source,
        hierarchy.version,
    ):
        raise ValueError("Crosswalk hierarchy identity does not match")
    if crosswalk.hierarchy_sha256 != hierarchy.fingerprint():
        raise ValueError("Crosswalk hierarchy assertions do not match")
    mappings = {entry.source_name: entry for entry in crosswalk.entries}
    if any(
        target not in hierarchy.names
        for entry in crosswalk.entries
        for target in entry.targets
    ):
        raise ValueError("Crosswalk references an undeclared taxon")
    category_counts: dict[str, int] = defaultdict(int)
    unresolved = 0
    lineage = []
    for source, count in sorted(observations.items()):
        entry = mappings.get(source)
        targets = entry.targets if entry is not None else ()
        possible = [hierarchy.category_candidates(target) for target in targets]
        unique = set.union(*(set(item) for item in possible)) if possible else set()
        supported_kind = entry is not None and entry.relation in {
            RelationKind.EXACT_SYNONYM,
            RelationKind.INCLUDED_IN,
        }
        if (
            supported_kind
            and possible
            and len(unique) == 1
            and all(len(item) == 1 for item in possible)
        ):
            if count:
                category_counts[next(iter(unique))] += count
            decision = "category_resolved"
        else:
            unresolved += count
            decision = "unresolved"
        lineage.append(
            (
                source,
                count,
                entry.relation.value if entry else None,
                targets,
                tuple(sorted(unique)),
                decision,
            )
        )
    return CrosswalkResult(
        crosswalk.source,
        crosswalk.version,
        hierarchy.source,
        hierarchy.version,
        hierarchy.fingerprint(),
        hierarchy.relations,
        hierarchy.categories,
        tuple(sorted(category_counts.items())),
        unresolved,
        tuple(lineage),
    )


def compare_crosswalks(
    hierarchy: Hierarchy,
    before: Crosswalk,
    after: Crosswalk,
    observations: Mapping[str, int],
) -> tuple[CrosswalkResult, CrosswalkResult, bool]:
    """Detect changed category totals under fixed observations and hierarchy."""
    if before.source != after.source:
        raise ValueError("Crosswalk comparison requires the same source")
    if before.version == after.version and {
        entry.source_name: (entry.relation, frozenset(entry.targets))
        for entry in before.entries
    } != {
        entry.source_name: (entry.relation, frozenset(entry.targets))
        for entry in after.entries
    }:
        raise ValueError("One crosswalk version cannot describe different mappings")
    left = evaluate_crosswalk(hierarchy, before, observations)
    right = evaluate_crosswalk(hierarchy, after, observations)
    return (
        left,
        right,
        (left.category_counts, left.unresolved_count)
        != (
            right.category_counts,
            right.unresolved_count,
        ),
    )
