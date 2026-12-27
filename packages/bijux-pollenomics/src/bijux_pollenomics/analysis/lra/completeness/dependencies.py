"""Propagate effective source and execution identities through declared products."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from hashlib import sha256
import heapq
import json


@dataclass(frozen=True, slots=True)
class ProductDependency:
    """A dependency declaration does not authenticate permissions or scientific use.

    The materializer must reassess real source uses before providing effective
    rights identities. This ledger records their consequences; an asserted
    `permitted` value is never an alternative source-use grant.
    """

    product_id: str
    sources: tuple[tuple[str, str], ...]
    configuration_sha256: str
    code_sha256: str
    effective_rights_sha256: str
    permitted: bool
    parents: tuple[str, ...] = ()
    figures: tuple[str, ...] = ()
    claims: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        names = (
            self.product_id,
            *(name for name, _pin in self.sources),
            *self.parents,
            *self.figures,
            *self.claims,
        )
        if any(
            not isinstance(name, str) or not name or name != name.strip()
            for name in names
        ):
            raise ValueError("Dependency identities require canonical text")
        if type(self.permitted) is not bool:
            raise ValueError(
                "Effective rights disposition requires an explicit Boolean"
            )
        if len(self.parents) != len(set(self.parents)) or len(self.sources) != len(
            dict(self.sources)
        ):
            raise ValueError("Dependency inputs are repeated")
        for digest in (
            self.configuration_sha256,
            self.code_sha256,
            self.effective_rights_sha256,
            *(digest for _name, digest in self.sources),
        ):
            if (
                not isinstance(digest, str)
                or len(digest) != 64
                or any(value not in "0123456789abcdef" for value in digest)
            ):
                raise ValueError("Dependency identities require SHA-256 pins")


@dataclass(frozen=True, slots=True)
class ProductState:
    product_id: str
    fingerprint: str
    permitted: bool
    figures: tuple[str, ...]
    claims: tuple[str, ...]


def dependency_states(nodes: Sequence[ProductDependency]) -> tuple[ProductState, ...]:
    """Bind transitive donors without relying on traversal or execution order."""
    indexed = {node.product_id: node for node in nodes}
    if len(indexed) != len(nodes):
        raise ValueError("Product dependency identity is repeated")
    if any(parent not in indexed for node in nodes for parent in node.parents):
        raise ValueError("Product dependency has an undeclared parent")
    states: dict[str, ProductState] = {}
    remaining = {name: len(node.parents) for name, node in indexed.items()}
    children: dict[str, list[str]] = {name: [] for name in indexed}
    for node in nodes:
        for parent in node.parents:
            children[parent].append(node.product_id)
    ready = [name for name, count in remaining.items() if count == 0]
    heapq.heapify(ready)
    while ready:
        identity = heapq.heappop(ready)
        node = indexed[identity]
        payload = asdict(node)
        payload["sources"] = sorted(node.sources)
        payload["parents"] = sorted(
            (parent, states[parent].fingerprint) for parent in node.parents
        )
        fingerprint = sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        states[identity] = ProductState(
            identity,
            fingerprint,
            node.permitted and all(states[parent].permitted for parent in node.parents),
            tuple(sorted(node.figures)),
            tuple(sorted(node.claims)),
        )
        for child in children[identity]:
            remaining[child] -= 1
            if remaining[child] == 0:
                heapq.heappush(ready, child)
    if len(states) != len(indexed):
        raise ValueError("Product dependencies contain a cycle")
    return tuple(states[name] for name in sorted(states))


def changed_products(
    previous: Sequence[ProductState], current: Sequence[ProductState]
) -> dict[str, list[str]]:
    """Expose changes through products, figures and claims; totals cannot certify reuse."""
    old = {row.product_id: row for row in previous}
    new = {row.product_id: row for row in current}
    if len(old) != len(previous) or len(new) != len(current):
        raise ValueError("A release repeats a product identity")
    changed = sorted(
        name
        for name in old.keys() & new.keys()
        if old[name].fingerprint != new[name].fingerprint
        or old[name].permitted != new[name].permitted
    )
    affected = [
        *(old[name] for name in old.keys() - new.keys()),
        *(new[name] for name in new.keys() - old.keys()),
        *(row for name in changed for row in (old[name], new[name])),
    ]
    return {
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
        "changed": changed,
        "rights_withheld": sorted(
            name for name, row in new.items() if not row.permitted
        ),
        "reusable": sorted(
            name
            for name in old.keys() & new.keys()
            if name not in changed and new[name].permitted
        ),
        "affected_figures": sorted(
            {figure for row in affected for figure in row.figures}
        ),
        "affected_claims": sorted({claim for row in affected for claim in row.claims}),
    }
