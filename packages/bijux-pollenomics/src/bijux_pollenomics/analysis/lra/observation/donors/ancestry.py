"""Trace target ownership through explicitly declared donor products."""

from collections import deque
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class SourceNode:
    """One source/product with physical-owner IDs and upstream products."""

    identity: str
    physical_owners: tuple[str, ...]
    parents: tuple[str, ...]
    ancestry_complete: bool


@dataclass(frozen=True, slots=True)
class DonorDecision:
    """Target-exclusion decision for one candidate background product."""

    identity: str
    status: Literal["excluded", "unresolved", "candidate"]
    target_owners: tuple[str, ...]


def classify_donors(
    target_owners: tuple[str, ...],
    nodes: tuple[SourceNode, ...],
    candidates: tuple[str, ...],
) -> tuple[DonorDecision, ...]:
    """Follow all declared parents, withholding products of incomplete ancestry.

    The supplied physical equivalence identities and graph are source claims;
    this check cannot establish that they are accurate or exhaustive.
    """

    def identifiers(values: object, *, nonempty: bool = False) -> bool:
        return (
            isinstance(values, tuple)
            and (bool(values) or not nonempty)
            and all(type(v) is str and bool(v) and v == v.strip() for v in values)
            and len(set(values)) == len(values)
        )

    if (
        not identifiers(target_owners, nonempty=True)
        or not isinstance(nodes, tuple)
        or not nodes
        or any(not isinstance(n, SourceNode) for n in nodes)
        or not identifiers(candidates, nonempty=True)
    ):
        raise ValueError("retained target, graph and candidate rosters required")
    if any(
        type(n.identity) is not str
        or not n.identity
        or n.identity != n.identity.strip()
        or not identifiers(n.physical_owners)
        or not identifiers(n.parents)
        or type(n.ancestry_complete) is not bool
        for n in nodes
    ):
        raise ValueError("valid source identities and explicit completeness required")
    by_id = {n.identity: n for n in nodes}
    if (
        len(by_id) != len(nodes)
        or any(parent not in by_id for n in nodes for parent in n.parents)
        or any(c not in by_id for c in candidates)
    ):
        raise ValueError("unique nodes and declared parents and candidates required")
    cache: dict[str, tuple[frozenset[str], bool]] = {}
    remaining = {n.identity: len(n.parents) for n in nodes}
    children: dict[str, list[str]] = {n.identity: [] for n in nodes}
    for node in nodes:
        for parent in node.parents:
            children[parent].append(node.identity)
    ready = deque(n.identity for n in nodes if not n.parents)
    while ready:
        identity = ready.popleft()
        node = by_id[identity]
        owners = set(node.physical_owners)
        for parent in node.parents:
            owners.update(cache[parent][0])
        cache[identity] = (
            frozenset(owners),
            node.ancestry_complete
            and bool(node.physical_owners or node.parents)
            and all(cache[parent][1] for parent in node.parents),
        )
        for child in children[identity]:
            remaining[child] -= 1
            if remaining[child] == 0:
                ready.append(child)
    if len(cache) != len(nodes):
        raise ValueError("source ancestry must be acyclic")
    decisions = []
    for identity in candidates:
        source_owners, complete = cache[identity]
        matched = tuple(sorted(source_owners.intersection(target_owners)))
        status: Literal["excluded", "unresolved", "candidate"] = (
            "excluded"
            if matched
            else "candidate"
            if complete and source_owners
            else "unresolved"
        )
        decisions.append(DonorDecision(identity, status, matched))
    return tuple(decisions)
