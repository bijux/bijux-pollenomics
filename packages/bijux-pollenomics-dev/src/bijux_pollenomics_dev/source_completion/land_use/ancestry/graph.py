"""Assess declared input reuse without equating unknown lineage with independence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Kind = Literal["observation", "prior", "model"]


@dataclass(frozen=True)
class Source:
    """A named source and its documented parents within the declared graph."""

    key: str
    kind: Kind
    parents: tuple[str, ...]
    ancestry_complete: bool


@dataclass(frozen=True)
class Assessment:
    """A scoped decision and the documented shared or unresolved ancestors."""

    decision: Literal["dependent", "unresolved", "disjoint_declared_lineage"]
    shared: tuple[str, ...]
    unresolved: tuple[str, ...]


def assess_lineage(
    sources: tuple[Source, ...], left: str, right: str, *, reference_reviewed: bool
) -> Assessment:
    """Refuse unsupported independence, preserving indirect shared input paths.

    Disjoint lineage is conditional on the completeness and independence
    declaration; it is not a proof of empirical or statistical independence.
    """
    if type(reference_reviewed) is not bool:
        raise ValueError("Reference review status must be explicit")
    nodes = {source.key: source for source in sources}
    if len(nodes) != len(sources) or left not in nodes or right not in nodes:
        raise ValueError(
            "Distinct graph source identities and known endpoints required"
        )
    if any(
        not node.key
        or node.kind not in ("observation", "prior", "model")
        or type(node.ancestry_complete) is not bool
        or len(set(node.parents)) != len(node.parents)
        or any(parent not in nodes for parent in node.parents)
        for node in sources
    ):
        raise ValueError("Incomplete or invalid lineage graph")

    def ancestors(key: str, visiting: set[str]) -> set[str]:
        if key in visiting:
            raise ValueError("Cyclic source lineage")
        node = nodes[key]
        result = {key}
        for parent in node.parents:
            result.update(ancestors(parent, visiting | {key}))
        return result

    # Validate even disconnected components so hidden cycles cannot pass a review.
    for key in nodes:
        ancestors(key, set())
    a, b = ancestors(left, set()), ancestors(right, set())
    shared = tuple(sorted(a & b))
    unresolved = tuple(sorted(key for key in a | b if not nodes[key].ancestry_complete))
    if shared:
        return Assessment("dependent", shared, unresolved)
    if unresolved or not reference_reviewed:
        return Assessment("unresolved", (), unresolved)
    return Assessment("disjoint_declared_lineage", (), ())


def require_claim(assessment: Assessment, *, independent_validation: bool) -> None:
    """Withhold independent validation unless the declared ancestry is disjoint."""
    if type(independent_validation) is not bool:
        raise ValueError("Claim intent must be explicit")
    if independent_validation and assessment.decision != "disjoint_declared_lineage":
        raise ValueError("Independent validation requires reviewed disjoint lineage")


def validation_disposition(assessment: Assessment, *, matched_support: bool) -> str:
    """Withhold validation claims on shared, unknown or unmatched source support.

    A conditional pass only reflects the caller's declared graph and matched
    support; it is neither source authentication nor empirical independence.
    """
    if type(matched_support) is not bool:
        raise ValueError("Matched source support must be explicit")
    if assessment.decision == "dependent":
        if not assessment.shared:
            raise ValueError("A dependent decision requires its shared source")
        return "withheld_shared_input"
    if assessment.decision == "unresolved":
        return "withheld_unresolved_ancestry"
    if (
        assessment.decision != "disjoint_declared_lineage"
        or assessment.shared
        or assessment.unresolved
    ):
        raise ValueError(
            "A disjoint decision cannot contain shared or unresolved sources"
        )
    if not matched_support:
        return "withheld_unqualified_support"
    return "conditional_on_declared_disjoint_lineage_and_matched_support"
