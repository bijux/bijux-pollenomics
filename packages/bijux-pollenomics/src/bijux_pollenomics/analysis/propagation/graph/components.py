"""Distinguish active-edge components from a fixed event universe."""

from collections.abc import Iterable
from dataclasses import dataclass

from ..network.models import _CANDIDATE_STATUSES, PropagationCandidate
from ..network.reconciliation import _connected_component_count


@dataclass(frozen=True)
class ComponentAccounting:
    """Counts for a declared fixed universe and its active-edge subgraph."""

    active_components: int
    isolated_events: int
    full_components: int


def account_components(
    event_ids: Iterable[str], candidates: Iterable[PropagationCandidate]
) -> ComponentAccounting:
    """Count isolates alongside the maintained active-edge component measure.

    The event universe and candidate records are caller-supplied; this check
    establishes their graph accounting, not event provenance or independence.
    A fixed universe is essential when comparing scenarios with different
    active endpoints. Non-candidate edges do not activate vertices.
    """
    event_ids = tuple(event_ids)
    candidates = tuple(candidates)
    if any(
        not isinstance(value, str) or not value or value.strip() != value
        for value in event_ids
    ):
        raise ValueError("Event identities must be nonempty literal strings")
    universe = set(event_ids)
    if len(universe) != len(event_ids):
        raise ValueError("Event identities must be distinct")
    active: set[str] = set()
    for row in candidates:
        if row.candidate_status not in _CANDIDATE_STATUSES:
            raise ValueError("Candidate status is not recognized")
        if row.source_event_id not in universe or row.target_event_id not in universe:
            raise ValueError("Candidate endpoints must belong to the event universe")
        if row.candidate_status in {"definite_candidate", "possible_candidate"}:
            active.update((row.source_event_id, row.target_event_id))
    count = _connected_component_count(candidates)
    isolates = len(universe - active)
    return ComponentAccounting(count, isolates, count + isolates)
