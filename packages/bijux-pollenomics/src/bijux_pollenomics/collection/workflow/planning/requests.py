from __future__ import annotations

from collections.abc import Iterable

from .layout import AVAILABLE_SOURCES

__all__ = ["normalize_requested_sources"]


def normalize_requested_sources(sources: Iterable[str]) -> tuple[str, ...]:
    """Validate all source tokens, then expand `all` or deduplicate in order.

    Blank tokens are invalid. The all selector may be combined with valid
    individual sources; it always yields the canonical complete source order.
    """
    requested = tuple(source.strip().casefold() for source in sources)
    if not requested:
        raise ValueError("At least one data source is required")
    for source in requested:
        if not source:
            raise ValueError("Data source selector cannot be blank")
        if source != "all" and source not in AVAILABLE_SOURCES:
            raise ValueError(f"Unsupported data source: {source}")
    if "all" in requested:
        return AVAILABLE_SOURCES

    unique_sources: list[str] = []
    for source in requested:
        if source not in unique_sources:
            unique_sources.append(source)
    return tuple(unique_sources)
