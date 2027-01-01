"""Finite, explicitly scoped taxonomic assertions and crosswalk accounting.

These checks establish consequences of supplied assertions only. They do not
admit a source taxonomy or establish that a pollen type is biologically correct.
An ecological association or a similarity edge never supplies taxon identity.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
import json


class RelationKind(StrEnum):
    """Kinds have distinct directions and do not share one transitive closure."""

    EXACT_SYNONYM = "exact_synonym"
    INCLUDED_IN = "included_in"
    SIMILAR_TO = "similar_to"
    ECOLOGICAL_ASSOCIATION = "ecological_association"


@dataclass(frozen=True, slots=True)
class Relation:
    """A source-scoped assertion; inclusion points from child to parent."""

    subject: str
    kind: RelationKind
    object: str
    source: str
    version: str


@dataclass(frozen=True, slots=True)
class Hierarchy:
    """One finite, declared hierarchy and universal category assertions."""

    source: str
    version: str
    names: tuple[str, ...]
    relations: tuple[Relation, ...]
    categories: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        if (
            type(self.source) is not str
            or not self.source.strip()
            or type(self.version) is not str
            or not self.version.strip()
            or type(self.names) is not tuple
            or type(self.relations) is not tuple
            or type(self.categories) is not tuple
            or not self.names
            or any(type(name) is not str or not name.strip() for name in self.names)
            or len(set(self.names)) != len(self.names)
        ):
            raise ValueError("Hierarchy requires a version and distinct names")
        names = set(self.names)
        for relation in self.relations:
            if (
                type(relation) is not Relation
                or not isinstance(relation.kind, RelationKind)
                or type(relation.subject) is not str
                or relation.subject not in names
                or type(relation.object) is not str
                or relation.object not in names
                or type(relation.source) is not str
                or not relation.source.strip()
                or type(relation.version) is not str
                or not relation.version.strip()
            ):
                raise ValueError(
                    "Relation requires known names and versioned provenance"
                )
        for assertion in self.categories:
            if type(assertion) is not tuple or len(assertion) != 2:
                raise ValueError("Category assertion requires an immutable pair")
            name, category = assertion
            if (
                type(name) is not str
                or name not in names
                or not isinstance(category, str)
                or not category.strip()
            ):
                raise ValueError(
                    "Category assertions require a known taxon and category"
                )
        for name in names:
            self._ancestors(name)

    def synonyms(self, name: str) -> frozenset[str]:
        """Close only exact-synonym assertions, symmetrically and transitively."""
        if name not in self.names:
            raise ValueError("Taxon is outside the declared hierarchy")
        result = {name}
        pending = [name]
        while pending:
            current = pending.pop()
            for edge in self.relations:
                if edge.kind != RelationKind.EXACT_SYNONYM:
                    continue
                other = (
                    edge.object
                    if edge.subject == current
                    else edge.subject
                    if edge.object == current
                    else None
                )
                if other is not None and other not in result:
                    result.add(other)
                    pending.append(other)
        return frozenset(result)

    def fingerprint(self) -> str:
        """Bind a hierarchy identity to its declared assertions, not just its label."""
        payload = {
            "source": self.source,
            "version": self.version,
            "names": sorted(self.names),
            "relations": sorted(
                (edge.subject, edge.kind.value, edge.object, edge.source, edge.version)
                for edge in self.relations
            ),
            "categories": sorted(self.categories),
        }
        return sha256(
            json.dumps(
                payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
        ).hexdigest()

    def _ancestors(self, name: str) -> frozenset[str]:
        """Follow child-to-parent inclusion and reject cycles between synonym classes."""
        completed: set[frozenset[str]] = set()
        active: set[frozenset[str]] = set()
        result: set[str] = set()

        def visit(group: frozenset[str]) -> None:
            if group in active:
                raise ValueError("Taxonomic inclusion contains a cycle")
            if group in completed:
                return
            active.add(group)
            result.update(group)
            for edge in self.relations:
                if edge.kind == RelationKind.INCLUDED_IN and edge.subject in group:
                    parent = self.synonyms(edge.object)
                    if parent == group:
                        raise ValueError(
                            "Taxonomic inclusion collapses a synonym class"
                        )
                    visit(parent)
            active.remove(group)
            completed.add(group)

        visit(self.synonyms(name))
        return frozenset(result)

    def category_candidates(self, name: str) -> frozenset[str]:
        """Apply declared universal category labels to exact names and ancestors.

        The caller must justify universal inheritance. Similarity and ecological
        association remain recorded assertions and do not add categories.
        """
        ancestors = self._ancestors(name)
        return frozenset(
            category for taxon, category in self.categories if taxon in ancestors
        )
