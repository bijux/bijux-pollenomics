"""Immutable JSON snapshots for published run metadata."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
import json
from typing import Any, cast


class _JsonMapping(Mapping[str, Any]):
    """Retain immutable bytes and return independent nested values to callers."""

    __slots__ = ("_content",)
    _content: str

    def __init__(self, content: str) -> None:
        object.__setattr__(self, "_content", content)

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError("Run metadata snapshot is immutable")

    def __delattr__(self, name: str) -> None:
        raise AttributeError("Run metadata snapshot is immutable")

    def _decoded(self) -> dict[str, Any]:
        return cast(dict[str, Any], json.loads(self._content))

    def __getitem__(self, key: str) -> Any:
        return self._decoded()[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._decoded())

    def __len__(self) -> int:
        return len(self._decoded())

    def __deepcopy__(self, memo: dict[int, Any]) -> _JsonMapping:
        """Share the immutable snapshot across copied result envelopes."""
        return self


def snapshot_mapping(value: Mapping[str, Any]) -> Mapping[str, Any]:
    """Snapshot already canonical metadata without changing its JSON encoding."""
    return _JsonMapping(
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    )
