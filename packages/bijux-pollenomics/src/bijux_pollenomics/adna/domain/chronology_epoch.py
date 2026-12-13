"""Select chronology semantics for a bounded, explicitly versioned build."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_EPOCH: ContextVar[str] = ContextVar("animal_chronology_epoch", default="legacy-v1")


def source_bound_chronology() -> bool:
    """Return whether the current build explicitly selected source-bound semantics."""
    return _EPOCH.get() == "source-bound-v2"


@contextmanager
def source_bound_chronology_epoch() -> Iterator[None]:
    """Scope the v2 policy to one build, including its source adapters."""
    token = _EPOCH.set("source-bound-v2")
    try:
        yield
    finally:
        _EPOCH.reset(token)
