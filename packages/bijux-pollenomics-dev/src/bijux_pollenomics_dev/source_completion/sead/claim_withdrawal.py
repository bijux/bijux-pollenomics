"""Pointwise SEAD support under bounded source-claim withdrawals."""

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
class PointwiseWithdrawal:
    """Per-year survival and a separate removal witness for each vulnerable year."""

    budget: int
    robust_phases: tuple[tuple[int, int], ...]
    vulnerable_phases: tuple[tuple[int, int], ...]
    vulnerable_witnesses: tuple[tuple[int, tuple[str, ...]], ...]


def pointwise_withdrawal(
    support: dict[int, set[str]], budget: int
) -> PointwiseWithdrawal:
    """Screen each represented year against every withdrawal within the budget."""
    if type(budget) is not int or budget < 0:
        raise ValueError("Withdrawal budget must be a nonnegative integer")
    if any(
        type(tick) is not int or tick < 0 or not ids for tick, ids in support.items()
    ):
        raise ValueError("Source support requires nonempty integer-year supporter sets")
    robust = [
        (tick, tick) for tick, ids in sorted(support.items()) if len(ids) > budget
    ]
    vulnerable = [
        (tick, tick) for tick, ids in sorted(support.items()) if len(ids) <= budget
    ]
    witnesses = tuple(
        (tick, tuple(sorted(ids)))
        for tick, ids in sorted(support.items())
        if len(ids) <= budget
    )
    return PointwiseWithdrawal(
        budget,
        tuple(coalesce_intervals(robust)),
        tuple(coalesce_intervals(vulnerable)),
        witnesses,
    )


def check_withdrawals(
    inputs: list[tuple[tuple[Claim, ...], dict[int, set[str]]]],
    budgets: tuple[int, ...],
    checker: Path,
) -> list[tuple[PointwiseWithdrawal, ...]]:
    """Check pointwise screens against exact source identities and a trusted checker."""
    from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
        _check_interval_batch,
        _ticks,
    )

    if not inputs:
        raise ValueError("SEAD withdrawal checking requires a nonempty site roster")
    if not budgets or len(set(budgets)) != len(budgets):
        raise ValueError("Withdrawal budgets must be nonempty and distinct")
    if any(type(budget) is not int or budget < 0 for budget in budgets):
        raise ValueError("Withdrawal budget must be a nonnegative integer")
    requests: list[dict[str, object]] = []
    results: list[tuple[PointwiseWithdrawal, ...]] = []
    for claims, support in inputs:
        if any(type(tick) is not int for tick in support) or _ticks(claims) != support:
            raise ValueError("Withdrawal support differs from the source claim roster")
        ids = {
            claim.identity: index
            for index, claim in enumerate(sorted(claims, key=lambda c: c.identity))
        }
        roster = [(ids[claim.identity], (claim.start, claim.end)) for claim in claims]
        screens = tuple(pointwise_withdrawal(support, budget) for budget in budgets)
        rows = [
            {"tick": tick, "budget": budget, "robust": len(supporters) > budget}
            for budget in budgets
            for tick, supporters in sorted(support.items())
        ]
        requests.append({"roster": roster, "rows": rows})
        results.append(screens)
    _check_interval_batch(
        requests, checker, "SEAD withdrawal checker refused certificate"
    )
    return results
