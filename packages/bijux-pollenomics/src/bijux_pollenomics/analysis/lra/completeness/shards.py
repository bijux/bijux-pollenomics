"""Declared shard identities remain observable even when their work list is empty."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256

from .requests import RunKey, partition_requests


@dataclass(frozen=True, slots=True)
class ShardReceipt:
    """Content of a separately verified shard receipt, not its authentication."""

    shard_id: str
    plan_sha256: str
    request_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if (
            not isinstance(self.shard_id, str)
            or not self.shard_id
            or self.shard_id != self.shard_id.strip()
        ):
            raise ValueError("A canonical shard identity is required")
        if type(self.request_ids) is not tuple:
            raise ValueError("Shard request identities must be immutable")
        for digest in (self.plan_sha256, *self.request_ids):
            if (
                not isinstance(digest, str)
                or len(digest) != 64
                or any(value not in "0123456789abcdef" for value in digest)
            ):
                raise ValueError("Shard identities require SHA-256 content digests")


def declared_shards(
    keys: Sequence[RunKey], *, shard_count: int
) -> tuple[ShardReceipt, ...]:
    """Bind a whole work plan and every declared partition before execution."""
    plan = sha256("\n".join(sorted(key.identity for key in keys)).encode()).hexdigest()
    return tuple(
        ShardReceipt(f"shard:{index}", plan, tuple(key.identity for key in items))
        for index, items in enumerate(partition_requests(keys, shard_count=shard_count))
    )


def shards_match(
    expected: Sequence[ShardReceipt], actual: Sequence[ShardReceipt]
) -> bool:
    """Compare already verified receipts, including empty-shard multiplicity.

    File attachment, authorisation and producer identity must be validated by
    the reader before supplying receipts here. A matching dictionary alone is
    not an authenticated execution or a claim of scientific acceptance.
    """
    if not expected or len({row.shard_id for row in expected}) != len(expected):
        raise ValueError("Distinct declared shard receipts are required")
    if Counter(row.shard_id for row in expected) != Counter(
        row.shard_id for row in actual
    ):
        return False
    lookup = {row.shard_id: row for row in actual}
    return all(
        row.plan_sha256 == lookup[row.shard_id].plan_sha256
        and Counter(row.request_ids) == Counter(lookup[row.shard_id].request_ids)
        for row in expected
    )
