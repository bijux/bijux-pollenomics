"""Check equal source-claim credit for retained SEAD support years."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
import json
from math import lcm
from pathlib import Path
import subprocess
from typing import TYPE_CHECKING, Literal, cast

if TYPE_CHECKING:
    from bijux_pollenomics_dev.source_completion.sead.temporal_support import Claim


@dataclass(frozen=True)
class CoverageAccount:
    """Native source claims, support, phase inventory and exact claim credits."""

    claims: tuple[Claim, ...]
    support: dict[int, set[str]]
    phases: list[tuple[int, int]]
    credit: dict[str, Fraction]


@dataclass(frozen=True)
class GroupedCoverageCredit:
    """One interval group, its source claim IDs and exact combined credit."""

    interval: tuple[int, int]
    claim_ids: tuple[str, ...]
    credit: Fraction


def _snapshot_accounts(inputs: list[CoverageAccount]) -> list[CoverageAccount]:
    """Own represented account containers before validation and serialization.

    Acquisition is sequential, so callers must avoid concurrent mutation while
    the snapshot is taken. Validation checks the resulting represented state.
    """
    result = []
    for account in inputs:
        if not isinstance(account.phases, list) or any(
            not isinstance(owners, (set, frozenset))
            for owners in account.support.values()
        ):
            raise ValueError("Coverage credit differs from the source claim roster")
        result.append(
            CoverageAccount(
                tuple(account.claims),
                {tick: set(owners) for tick, owners in account.support.items()},
                list(account.phases),
                dict(account.credit),
            )
        )
    return result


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
    for account in _snapshot_accounts(inputs):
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


def check_grouped_coverage_credits(
    inputs: list[CoverageAccount], checker: Path
) -> list[tuple[GroupedCoverageCredit, ...]]:
    """Return checked interval groups and their source-claim credit totals."""
    from bijux_pollenomics_dev.source_completion.sead.temporal_support import (
        _check_interval_batch,
    )

    inputs = _snapshot_accounts(inputs)
    requests, _ = _prepare_accounts(inputs, include_bounds=False)
    results: list[tuple[GroupedCoverageCredit, ...]] = []
    for account, request in zip(inputs, requests, strict=True):
        members: dict[tuple[int, int], list[str]] = defaultdict(list)
        for claim in account.claims:
            members[(claim.start, claim.end)].append(claim.identity)
        grouped = tuple(
            GroupedCoverageCredit(
                bounds,
                tuple(sorted(ids)),
                sum((account.credit[identity] for identity in ids), Fraction()),
            )
            for bounds, ids in sorted(members.items())
        )
        denom = cast(int, request["denom"])
        scaled = [group.credit * denom for group in grouped]
        if any(value.denominator != 1 for value in scaled):
            raise ValueError("Grouped credit has no exact common-denominator encoding")
        request["groups"] = [
            (len(group.claim_ids), group.interval) for group in grouped
        ]
        request["totals"] = [value.numerator for value in scaled]
        results.append(grouped)
    _check_interval_batch(
        {"mode": "grouped", "requests": requests},
        checker,
        "SEAD grouped coverage checker refused account",
    )
    return results


def check_joint_coverage_allocation(
    account: CoverageAccount, allocations: dict[int, dict[str, Fraction]], checker: Path
) -> dict[str, Fraction]:
    """Check one common allocation; rejection does not prove infeasibility.

    Credits describe represented source-year support, not event probability or
    continuous occupation. The caller supplies the source account and witness.
    Common-denominator construction has no resource bound for untrusted input.
    """
    account = _snapshot_accounts([account])[0]
    if any(not isinstance(row, Mapping) for row in allocations.values()):
        raise ValueError("Allocation rows require nonnegative exact claim credits")
    allocations = {tick: dict(row) for tick, row in allocations.items()}
    requests, _ = _prepare_accounts([account], include_bounds=False)
    request = requests[0]
    if set(allocations) != set(account.support) or any(
        type(tick) is not int for tick in allocations
    ):
        raise ValueError("Allocation must represent every supported year exactly")
    ordered = sorted(account.claims, key=lambda c: (c.start, c.end, c.identity))
    ids = [claim.identity for claim in ordered]
    for row in allocations.values():
        if set(row) != set(ids) or any(
            not isinstance(value, Fraction) or value < 0 for value in row.values()
        ):
            raise ValueError("Allocation rows require nonnegative exact claim credits")
    denominator = lcm(
        cast(int, request["denom"]),
        *(value.denominator for row in allocations.values() for value in row.values()),
    )
    ticks = [tick for lo, hi in reversed(account.phases) for tick in range(lo, hi + 1)]
    rows = [
        [int(allocations[tick][identity] * denominator) for identity in ids]
        for tick in ticks
    ]
    totals = [
        sum((allocations[tick][identity] for tick in ticks), Fraction())
        for identity in ids
    ]
    request["denom"] = denominator
    request["reported"] = [
        int(account.credit[identity] * denominator) for identity in ids
    ]
    request["rows"] = rows
    request["totals"] = [int(value * denominator) for value in totals]
    process = subprocess.run(
        [str(checker)],
        input=json.dumps({"mode": "joint", "requests": requests}).encode(),
        capture_output=True,
        timeout=30,
        check=False,
    )
    if (process.returncode, process.stdout) != (0, b"joint-accepted\n"):
        raise ValueError("SEAD joint coverage allocation checker refused witness")
    return dict(zip(ids, totals, strict=True))


def check_joint_credit_conservation(
    account: CoverageAccount, totals: dict[str, Fraction], checker: Path
) -> Literal["impossible", "inconclusive"]:
    """Screen a complete claim-total roster for necessary conservation.

    Equal totals remain inconclusive: they do not establish an assignment.
    Source support is not event probability or evidence of occupation. The
    common-denominator construction is unbounded and requires trusted input.
    """
    account = _snapshot_accounts([account])[0]
    if not isinstance(totals, Mapping):
        raise ValueError(
            "Claim totals require the complete roster and nonnegative fractions"
        )
    totals = dict(totals)
    requests, _ = _prepare_accounts([account], include_bounds=False)
    request = requests[0]
    ordered = sorted(account.claims, key=lambda c: (c.start, c.end, c.identity))
    ids = [claim.identity for claim in ordered]
    if set(totals) != set(ids) or any(
        type(value) is not Fraction or value < 0 for value in totals.values()
    ):
        raise ValueError(
            "Claim totals require the complete roster and nonnegative fractions"
        )
    denom = lcm(
        cast(int, request["denom"]), *(value.denominator for value in totals.values())
    )
    request["denom"] = denom
    request["reported"] = [int(account.credit[identity] * denom) for identity in ids]
    request["totals"] = [int(totals[identity] * denom) for identity in ids]
    try:
        process = subprocess.run(
            [str(checker)],
            input=json.dumps({"mode": "conservation", **request}).encode(),
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError("SEAD conservation checker could not run") from error
    if (process.returncode, process.stdout) == (0, b"conservation-impossible\n"):
        return "impossible"
    if (process.returncode, process.stdout) == (0, b"conservation-inconclusive\n"):
        return "inconclusive"
    raise ValueError("SEAD conservation checker refused account")
