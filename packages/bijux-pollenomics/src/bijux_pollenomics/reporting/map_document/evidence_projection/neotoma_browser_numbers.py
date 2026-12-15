"""Protect Neotoma browser records from integer precision loss."""

from collections.abc import Mapping

_MAX_SAFE_INTEGER = 2**53 - 1


def require_browser_safe_integers(value: object) -> None:
    """Refuse native integers that JSON cannot preserve through JavaScript numbers."""
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, bool):
            continue
        if isinstance(item, int):
            if abs(item) > _MAX_SAFE_INTEGER:
                raise ValueError(
                    "Neotoma browser record exceeds JavaScript safe integer range"
                )
        elif isinstance(item, Mapping):
            pending.extend(item.values())
        elif isinstance(item, (list, tuple)):
            pending.extend(item)
