"""Canonical event collection and manifest encoding."""

from __future__ import annotations

from collections.abc import Sequence
import hashlib
import json

from .errors import EventValidationError
from .models import PhenomenonEvent


def require_same_event_build(events: Sequence[PhenomenonEvent]) -> None:
    """Refuse unqualified cross-build event combinations before evaluation."""
    if len({event.build_id for event in events}) > 1:
        raise EventValidationError(
            "invalid_event_schema", "all events in one evaluation require one build_id"
        )


def _deduplicate_events(
    events: Sequence[PhenomenonEvent],
) -> tuple[tuple[PhenomenonEvent, ...], int]:
    by_id: dict[str, PhenomenonEvent] = {}
    duplicate_count = 0
    for event in events:
        existing = by_id.get(event.event_id)
        if existing is None:
            by_id[event.event_id] = event
        elif existing == event:
            duplicate_count += 1
            # Equal numeric values can have distinct JSON spellings; retain the
            # same actual input representative regardless of input order.
            if _event_encoding(event) < _event_encoding(existing):
                by_id[event.event_id] = event
        else:
            raise EventValidationError(
                "invalid_event_schema",
                f"conflicting records share event_id {event.event_id}",
            )
    return tuple(by_id[key] for key in sorted(by_id)), duplicate_count


def _event_encoding(event: PhenomenonEvent) -> str:
    return json.dumps(event._identity_dict(), sort_keys=True, separators=(",", ":"))


def _event_manifest_digest(events: Sequence[PhenomenonEvent]) -> str:
    payload = [
        event._identity_dict() for event in sorted(events, key=lambda row: row.event_id)
    ]
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
