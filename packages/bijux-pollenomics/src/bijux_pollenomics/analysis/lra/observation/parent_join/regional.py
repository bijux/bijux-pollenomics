"""Conservative exact identity joins for declared regional parents."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class ParentKey:
    """All declared parent compatibility dimensions for one target request."""

    target: str
    time_system: str
    window: str
    edition: str
    taxa: tuple[str, ...]
    parameters: str
    geometry: str
    exclusion: str
    realization: str
    units: str


@dataclass(frozen=True)
class Parent:
    """A named regional parent with its complete declared key."""

    identity: str
    key: ParentKey


@dataclass(frozen=True)
class JoinResult:
    """One expected request with a unique parent or a specific refusal."""

    request: ParentKey
    status: Literal["matched", "no_parent", "ambiguous"]
    parent: str | None
    candidates: tuple[str, ...]


def _key(key: ParentKey) -> None:
    if not isinstance(key, ParentKey):
        raise ValueError("complete parent key required")
    labels = (
        key.target,
        key.time_system,
        key.window,
        key.edition,
        key.parameters,
        key.geometry,
        key.exclusion,
        key.realization,
        key.units,
    )
    if any(type(x) is not str or not x or x != x.strip() for x in labels):
        raise ValueError("all key identities must be canonical nonempty strings")
    if (
        not isinstance(key.taxa, tuple)
        or not key.taxa
        or any(type(x) is not str or not x or x != x.strip() for x in key.taxa)
        or len(set(key.taxa)) != len(key.taxa)
    ):
        raise ValueError("ordered, unique taxon identities required")


def join_parents(
    requests: tuple[ParentKey, ...], parents: tuple[Parent, ...]
) -> tuple[JoinResult, ...]:
    """Retain every request; match exactly one parent, or preserve refusal.

    Keys are assertions supplied by the caller, not proof of source identity,
    compatible scientific populations or independently verified equivalence.
    """
    if not isinstance(requests, tuple) or not isinstance(parents, tuple):
        raise ValueError("request and parent rosters must be tuples")
    for key in requests:
        _key(key)
    if len(set(requests)) != len(requests):
        raise ValueError("expected requests must be unique")
    parent_names: set[str] = set()
    for parent in parents:
        if (
            not isinstance(parent, Parent)
            or type(parent.identity) is not str
            or not parent.identity
            or parent.identity != parent.identity.strip()
            or parent.identity in parent_names
        ):
            raise ValueError("parent identities must be unique and canonical")
        parent_names.add(parent.identity)
        _key(parent.key)
    outcomes: list[JoinResult] = []
    for request in requests:
        matches = tuple(p.identity for p in parents if p.key == request)
        if not matches:
            outcomes.append(JoinResult(request, "no_parent", None, matches))
        elif len(matches) > 1:
            outcomes.append(JoinResult(request, "ambiguous", None, matches))
        else:
            outcomes.append(JoinResult(request, "matched", matches[0], matches))
    return tuple(outcomes)
