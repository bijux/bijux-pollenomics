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


def _prepare_accounts(
    inputs: list[CoverageAccount], *, include_bounds: bool
) -> tuple[list[dict[str, object]], list[dict[str, tuple[int, int]]]]:
    """Bind source accounts to exact checker requests."""
    from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
        diagnostics,
    )

    if not inputs:
        raise ValueError(
            "SEAD coverage credit checking requires a nonempty site roster"
        )
    requests: list[dict[str, object]] = []
    bounds: list[dict[str, tuple[int, int]]] = []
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
        request: dict[str, object] = {
            "roster": roster,
            "phases": account.phases,
            "denom": denom,
            "reported": reported,
        }
        site_bounds = {
            claim.identity: (
                native["exclusive"][claim.identity],
                sum(
                    claim.identity in supporters
                    for supporters in account.support.values()
                ),
            )
            for claim in ordered
        }
        if include_bounds:
            request["lower"] = [site_bounds[claim.identity][0] for claim in ordered]
            request["upper"] = [site_bounds[claim.identity][1] for claim in ordered]
        requests.append(request)
        bounds.append(site_bounds)
    return requests, bounds


def check_coverage_credits(inputs: list[CoverageAccount], checker: Path) -> None:
    """Check exact equal-share totals against a trusted Lean executable."""
    from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
        _check_interval_batch,
    )

    requests, _ = _prepare_accounts(inputs, include_bounds=False)
    _check_interval_batch(
        requests, checker, "SEAD coverage credit checker refused account"
    )


def check_coverage_bounds(
    inputs: list[CoverageAccount], checker: Path
) -> list[dict[str, tuple[int, int]]]:
    """Check sharp source-claim credit bounds under per-year allocations."""
    from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
        _check_interval_batch,
    )

    requests, bounds = _prepare_accounts(inputs, include_bounds=True)
    _check_interval_batch(
        {"mode": "bounds", "requests": requests},
        checker,
        "SEAD coverage bounds checker refused account",
    )
    return bounds
