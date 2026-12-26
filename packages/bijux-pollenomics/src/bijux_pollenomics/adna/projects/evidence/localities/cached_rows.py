"""Protect cached locality rows from caller mutation within one source run."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from functools import cache, wraps
from typing import ParamSpec, Protocol, cast

P = ParamSpec("P")
Rows = tuple[dict[str, object], ...]


class CachedRows(Protocol[P]):
    """A cached row builder with explicit source-refresh invalidation."""

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> Rows: ...

    def cache_clear(self) -> None: ...


def isolated_cached_rows(builder: Callable[P, Rows]) -> CachedRows[P]:
    """Cache computation while returning independently mutable row objects."""
    cached = cache(builder)

    @wraps(builder)
    def read(*args: P.args, **kwargs: P.kwargs) -> Rows:
        return deepcopy(cached(*args, **kwargs))  # type: ignore[arg-type]

    read.cache_clear = cached.cache_clear  # type: ignore[attr-defined]
    return cast(CachedRows[P], read)
