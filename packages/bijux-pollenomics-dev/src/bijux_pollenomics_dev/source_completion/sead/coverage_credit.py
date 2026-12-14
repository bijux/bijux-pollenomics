"""Check equal source-claim credit for retained SEAD support years."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import lcm
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from bijux_pollenomics_dev.source_completion.sead.temporal_support import Claim


@dataclass(frozen=True)
class CoverageAccount:
    """Native source claims, support, phase inventory and exact claim credits."""

    claims: tuple[Claim, ...]
    support: dict[int, set[str]]
    phases: list[tuple[int, int]]
    credit: dict[str, Fraction]


def check_coverage_credits(inputs: list[CoverageAccount], checker: Path) -> None:
    """Check exact equal-share totals against a trusted Lean executable."""
    from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
        _check_interval_batch,
        diagnostics,
    )

    if not inputs:
        raise ValueError(
            "SEAD coverage credit checking requires a nonempty site roster"
        )
    requests: list[dict[str, object]] = []
    for account in inputs:
        native = diagnostics(account.claims)
        if (
            any(type(tick) is not int for tick in account.support)
            or any(not isinstance(value, Fraction) for value in account.credit.values())
            or native["support"] != account.support
            or native["phases"] != account.phases
            or native["credit"] != account.credit
        ):
            raise ValueError("Coverage credit differs from the source claim roster")
        ids = {
            claim.identity: index
            for index, claim in enumerate(
                sorted(account.claims, key=lambda c: c.identity)
            )
        }
        ordered = sorted(account.claims, key=lambda c: (c.start, c.end, c.identity))
        roster = [(ids[c.identity], (c.start, c.end)) for c in ordered]
        denom = lcm(1, *(len(supporters) for supporters in account.support.values()))
        reported = []
        for claim in ordered:
            scaled = account.credit[claim.identity] * denom
            if scaled.denominator != 1:
                raise ValueError(
                    "Coverage credit has no exact common-denominator encoding"
                )
            reported.append(scaled.numerator)
        requests.append(
            {
                "roster": roster,
                "phases": account.phases,
                "denom": denom,
                "reported": reported,
            }
        )
    _check_interval_batch(
        requests, checker, "SEAD coverage credit checker refused account"
    )
