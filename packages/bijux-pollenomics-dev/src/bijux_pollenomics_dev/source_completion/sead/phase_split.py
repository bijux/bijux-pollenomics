"""Minimum joint source-claim withdrawals that split a SEAD support phase."""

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
class PhaseSplit:
    """One minimum withdrawal and surviving years on both sides of its gap."""

    removed_claim_ids: tuple[str, ...]
    left_year_bp: int
    missing_year_bp: int
    right_year_bp: int


def minimum_phase_split(
    support: dict[int, set[str]], lo: int, hi: int
) -> PhaseSplit | None:
    """Return an attaining split or None if no claim withdrawal can split the phase."""
    if type(lo) is not int or type(hi) is not int or lo < 0 or hi < lo:
        raise ValueError("Valid closed integer BP phase required")
    if (lo > 0 and lo - 1 in support) or hi + 1 in support:
        raise ValueError("Phase must be maximal")
    if any(not support.get(year) for year in range(lo, hi + 1)):
        raise ValueError("Phase must be fully supported")
    candidates: list[tuple[int, int, int, int, tuple[str, ...]]] = []
    for tick in range(lo + 1, hi):
        removed = support[tick]
        left = next((t for t in range(lo, tick) if support[t] - removed), None)
        right = next((t for t in range(tick + 1, hi + 1) if support[t] - removed), None)
        if left is not None and right is not None:
            candidates.append((len(removed), tick, left, right, tuple(sorted(removed))))
    if not candidates:
        return None
    _, tick, left, right, removed_ids = min(candidates)
    return PhaseSplit(removed_ids, left, tick, right)


def check_phase_splits(
    inputs: list[tuple[tuple[Claim, ...], dict[int, set[str]], list[tuple[int, int]]]],
    checker: Path,
) -> list[tuple[PhaseSplit | None, ...]]:
    """Check every phase against a trusted Lean executable and source roster."""
    from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
        _check_interval_batch,
        _require_bp_intervals,
        _ticks,
    )

    if not inputs:
        raise ValueError("SEAD phase split checking requires a nonempty site roster")
    requests: list[dict[str, object]] = []
    results: list[tuple[PhaseSplit | None, ...]] = []
    for claims, support, phases in inputs:
        if any(type(tick) is not int for tick in support) or _ticks(claims) != support:
            raise ValueError("Phase support differs from the source claim roster")
        _require_bp_intervals(phases)
        if coalesce_intervals([(claim.start, claim.end) for claim in claims]) != phases:
            raise ValueError("Phase inventory differs from source claim support")
        ids = {
            claim.identity: index
            for index, claim in enumerate(sorted(claims, key=lambda c: c.identity))
        }
        roster = [
            (ids[claim.identity], (claim.start, claim.end))
            for claim in sorted(claims, key=lambda c: (c.start, c.end, c.identity))
        ]
        splits = tuple(minimum_phase_split(support, lo, hi) for lo, hi in phases)
        targets = [
            {
                "lo": lo,
                "hi": hi,
                "hasSplit": split is not None,
                "best": len(split.removed_claim_ids) if split else 0,
                "left": split.left_year_bp if split else 0,
                "missing": split.missing_year_bp if split else 0,
                "right": split.right_year_bp if split else 0,
            }
            for (lo, hi), split in zip(phases, splits, strict=True)
        ]
        requests.append({"roster": roster, "phases": phases, "targets": targets})
        results.append(splits)
    _check_interval_batch(
        requests, checker, "SEAD phase split checker refused certificate"
    )
    return results
