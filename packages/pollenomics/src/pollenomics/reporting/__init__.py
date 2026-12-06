"""Compatibility facade for the canonical reporting surface."""

from __future__ import annotations

from typing import TYPE_CHECKING as _TYPE_CHECKING
from typing import Any as _Any

import bijux_pollenomics.reporting as _runtime
from bijux_pollenomics.reporting import __all__ as __all__

if _TYPE_CHECKING:
    from bijux_pollenomics.reporting import *  # noqa: F403


def __getattr__(name: str) -> _Any:
    """Resolve public reporting exports through their canonical owner."""
    if name not in __all__:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    return globals().setdefault(name, getattr(_runtime, name))


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
