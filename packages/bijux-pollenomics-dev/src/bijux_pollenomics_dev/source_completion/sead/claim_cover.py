"""Minimum source-claim covers of represented SEAD support, with witnesses."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from bijux_pollenomics.collection.sources.sead.evidence.review.interval_sets import (
    coalesce_intervals,
)

if TYPE_CHECKING:
    from bijux_pollenomics_dev.source_completion.sead.temporal_support import Claim


@dataclass(frozen=True)
class ClaimCover:
    """Selected source claims and distinct ticks proving the count is minimal."""

    selected: tuple[Claim, ...]
    witnesses: tuple[int, ...]
    phases: tuple[tuple[int, int], ...]


def minimum_cover(claims: tuple[Claim, ...]) -> ClaimCover:
    """Cover each supported integer BP tick using as few source claims as possible."""
    identities: set[str] = set()
    for claim in claims:
        if (
            not isinstance(claim.identity, str)
            or not claim.identity
            or claim.identity in identities
            or type(claim.start) is not int
            or type(claim.end) is not int
            or claim.start < 0
            or claim.start > claim.end
        ):
            raise ValueError("Distinct claims with valid closed BP intervals required")
        identities.add(claim.identity)
    phases = coalesce_intervals([(c.start, c.end) for c in claims])
    selected: list[Claim] = []
    witnesses: list[int] = []
    for lo, hi in phases:
        tick = lo
        while tick <= hi:
            available = [c for c in claims if c.start <= tick <= c.end]
            if not available:
                raise ValueError("Source phase has an uncovered tick")
            chosen = min(available, key=lambda c: (-c.end, c.identity))
            selected.append(chosen)
            witnesses.append(tick)
            tick = chosen.end + 1
    return ClaimCover(tuple(selected), tuple(witnesses), tuple(phases))


def check_claim_covers(
    inputs: list[tuple[tuple[Claim, ...], ClaimCover]], checker: Path
) -> None:
    """Check covers using a trusted Lean executable and exact source identities."""
    from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
        _check_interval_batch,
        _require_bp_intervals,
    )

    if not inputs:
        raise ValueError("SEAD claim cover checking requires a nonempty site roster")
    request: list[dict[str, object]] = []
    for claims, cover in inputs:
        source = {claim.identity: claim for claim in claims}
        selected_ids = [claim.identity for claim in cover.selected]
        if (
            len(source) != len(claims)
            or any(not isinstance(identity, str) or not identity for identity in source)
            or len(set(selected_ids)) != len(selected_ids)
            or any(source.get(claim.identity) != claim for claim in cover.selected)
        ):
            raise ValueError(
                "SEAD claim cover identities differ from the source roster"
            )
        roster = sorted((c.start, c.end) for c in claims)
        selected = sorted((c.start, c.end) for c in cover.selected)
        phases = list(cover.phases)
        for group in (roster, selected, phases):
            _require_bp_intervals(group)
        if any(type(tick) is not int or tick < 0 for tick in cover.witnesses):
            raise ValueError("SEAD claim cover witnesses must be nonnegative integers")
        request.append(
            {
                "roster": roster,
                "selected": selected,
                "phases": phases,
                "witnesses": cover.witnesses,
            }
        )
    _check_interval_batch(
        request, checker, "SEAD claim cover checker refused certificate"
    )
