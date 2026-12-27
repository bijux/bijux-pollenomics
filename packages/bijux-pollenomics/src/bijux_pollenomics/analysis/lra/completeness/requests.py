"""Stable analytical request identities and bounded deterministic partitions."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from hashlib import sha256
import json


@dataclass(frozen=True, order=True, slots=True)
class RunKey:
    """Declared support and method identity, without asserting admissibility."""

    source_edition: str
    scope: str
    entity_kind: str
    entity_id: str
    native_owner_sha256: str
    chronology: str
    window: str
    panel: str
    method: str
    scenario: str

    def __post_init__(self) -> None:
        for name, value in asdict(self).items():
            if not isinstance(value, str) or not value or value != value.strip():
                raise ValueError(f"Request {name} requires canonical nonempty text")
        if len(self.native_owner_sha256) != 64 or any(
            digit not in "0123456789abcdef" for digit in self.native_owner_sha256
        ):
            raise ValueError("A native owner-chain SHA-256 is required")

    @property
    def identity(self) -> str:
        """Hash all axes rather than a potentially ambiguous delimiter join."""
        return sha256(
            json.dumps(asdict(self), sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()


def partition_requests(
    keys: Sequence[RunKey], *, shard_count: int
) -> tuple[tuple[RunKey, ...], ...]:
    """Partition every distinct request, independently of arrival order."""
    if type(shard_count) is not int or shard_count < 1:
        raise ValueError("A positive integer shard count is required")
    if len(set(keys)) != len(keys):
        raise ValueError("Repeated requests cannot enter a partition")
    shards: list[list[RunKey]] = [[] for _ in range(shard_count)]
    for key in sorted(keys):
        shards[int(key.identity, 16) % shard_count].append(key)
    return tuple(tuple(shard) for shard in shards)
