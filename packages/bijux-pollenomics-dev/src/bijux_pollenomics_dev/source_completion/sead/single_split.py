"""Check the exhaustive SEAD single-claim split classification."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from bijux_pollenomics_dev.source_completion.sead.temporal_support import Claim


def check_single_splits(
    inputs: list[
        tuple[
            tuple[Claim, ...],
            dict[int, set[str]],
            list[tuple[int, int]],
            list[tuple[str, int, int, int]],
        ]
    ],
    checker: Path,
) -> None:
    """Check every source claim against every retained phase and native split row."""
    from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
        _check_interval_batch,
        diagnostics,
    )

    if not inputs:
        raise ValueError("SEAD single-split checking requires a nonempty site roster")
    requests: list[dict[str, object]] = []
    for claims, support, phases, splits in inputs:
        expected = diagnostics(claims)
        if (
            any(type(tick) is not int for tick in support)
            or expected["support"] != support
            or expected["phases"] != phases
            or expected["splits"] != splits
        ):
            raise ValueError(
                "Single-split account differs from the source claim roster"
            )
        ids = {
            claim.identity: index
            for index, claim in enumerate(sorted(claims, key=lambda c: c.identity))
        }
        roster = [
            (ids[claim.identity], (claim.start, claim.end))
            for claim in sorted(claims, key=lambda c: (c.start, c.end, c.identity))
        ]
        targets = [
            {
                "lo": lo,
                "hi": hi,
                "selected": sorted(
                    ids[identity]
                    for identity, phase_lo, phase_hi, _ in splits
                    if (phase_lo, phase_hi) == (lo, hi)
                ),
            }
            for lo, hi in phases
        ]
        requests.append({"roster": roster, "phases": phases, "targets": targets})
    _check_interval_batch(
        requests, checker, "SEAD single-split checker refused account"
    )
