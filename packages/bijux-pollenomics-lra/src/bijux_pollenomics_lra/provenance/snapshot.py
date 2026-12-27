"""Immutable JSON snapshots for published run metadata."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
import json
from types import MappingProxyType
from typing import Any


class _JsonMapping(Mapping[str, Any]):
    """Retain immutable bytes and return independent nested values to callers."""

    __slots__ = ("_encoded",)
    _encoded: Mapping[str, str]

    def __init__(self, value: Mapping[str, Any]) -> None:
        encoded = {
            key: json.dumps(
                item,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            )
            for key, item in value.items()
        }
        for key, item in encoded.items():
            key.encode("utf-8")
            item.encode("utf-8")
        object.__setattr__(self, "_encoded", MappingProxyType(encoded))

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError("Run metadata snapshot is immutable")

    def __delattr__(self, name: str) -> None:
        raise AttributeError("Run metadata snapshot is immutable")

    def __getitem__(self, key: str) -> Any:
        return json.loads(self._encoded[key])

    def __iter__(self) -> Iterator[str]:
        return iter(self._encoded)

    def __len__(self) -> int:
        return len(self._encoded)

    def __deepcopy__(self, memo: dict[int, Any]) -> _JsonMapping:
        """Share the immutable snapshot across copied result envelopes."""
        return self


def snapshot_mapping(value: Mapping[str, Any]) -> Mapping[str, Any]:
    """Snapshot already canonical metadata without changing its JSON encoding."""
    return _JsonMapping(value)
