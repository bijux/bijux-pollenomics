"""Exact common-claim withdrawal effects for bounded finite site rosters."""

from dataclasses import dataclass
from itertools import combinations
from math import comb
from pathlib import Path

from .claim_cover import minimum_cover
from .temporal_support import Claim, _ticks

MAX_CAPTURE_WORK = 5_000_000
MAX_ENUMERATION_WORK = 25_000_000


class JointWithdrawalLimit(ValueError):
    """The exact computation exceeds a declared finite work limit."""


@dataclass(frozen=True)
class JointWithdrawal:
    """One attaining removal set and its exact maximum loss of supported years."""

    budget: int
    withdrawn: tuple[str, ...]
    lost_years: tuple[int, ...]
    pointwise_vulnerable: int
    candidates_examined: int


def _prepare(
    claims: tuple[Claim, ...], budget: int, max_operations: int
) -> tuple[dict[int, set[str]], tuple[tuple[int, int], ...], tuple[str, ...], int]:
    if type(budget) is not int or not 0 <= budget <= 2:
        raise ValueError("Withdrawal budget must be an integer from zero to two")
    if type(max_operations) is not int or max_operations < 1:
        raise ValueError("Work limit must be a positive integer")
    if len(claims) > 384:
        raise JointWithdrawalLimit(
            "Exact joint withdrawal exceeds the declared work limit"
        )
    phases = minimum_cover(claims).phases
    identities = tuple(sorted(claim.identity for claim in claims))
    max_selected = min(budget, len(identities))
    candidate_count = sum(
        comb(len(identities), size) for size in range(max_selected + 1)
    )
    covered = sum(hi - lo + 1 for lo, hi in phases)
    capture = sum(claim.end - claim.start + 1 for claim in claims)
    initial_work = capture + len(identities) * covered
    if covered > 10000 or initial_work > min(max_operations, MAX_CAPTURE_WORK):
        raise JointWithdrawalLimit(
            "Exact joint withdrawal exceeds the declared work limit"
        )
    support = _ticks(claims)
    vulnerable = sum(len(supporters) <= budget for supporters in support.values())
    if initial_work + candidate_count * vulnerable * 4 > min(
        max_operations, MAX_ENUMERATION_WORK
    ):
        raise JointWithdrawalLimit(
            "Exact joint withdrawal exceeds the declared work limit"
        )
    return support, phases, identities, candidate_count


def maximum_joint_loss(
    claims: tuple[Claim, ...],
    budget: int,
    *,
    max_operations: int = MAX_ENUMERATION_WORK,
) -> JointWithdrawal:
    """Find an exact optimum or refuse before enumeration exceeds the work limit."""
    support, _, identities, candidate_count = _prepare(claims, budget, max_operations)
    vulnerable = tuple(
        (tick, supporters)
        for tick, supporters in sorted(support.items())
        if len(supporters) <= budget
    )
    best: tuple[str, ...] = ()
    best_lost: tuple[int, ...] = ()
    for size in range(min(budget, len(identities)) + 1):
        for selected in combinations(identities, size):
            chosen = set(selected)
            lost = tuple(
                tick for tick, supporters in vulnerable if supporters <= chosen
            )
            if len(lost) > len(best_lost):
                best, best_lost = selected, lost
    return JointWithdrawal(budget, best, best_lost, len(vulnerable), candidate_count)


def _joint_request(
    claims: tuple[Claim, ...], result: JointWithdrawal
) -> dict[str, object]:
    """Bind a proposed certificate to its complete source roster."""
    support, phases, identities, candidate_count = _prepare(
        claims, result.budget, MAX_ENUMERATION_WORK
    )
    if (
        any(type(identity) is not str for identity in result.withdrawn)
        or any(type(tick) is not int for tick in result.lost_years)
        or type(result.candidates_examined) is not int
        or len(set(result.withdrawn)) != len(result.withdrawn)
        or not set(result.withdrawn) <= set(identities)
        or len(result.withdrawn) > result.budget
        or tuple(sorted(set(result.lost_years))) != result.lost_years
        or not set(result.lost_years) <= set(support)
        or type(result.pointwise_vulnerable) is not int
        or result.pointwise_vulnerable < 0
        or result.candidates_examined != candidate_count
    ):
        raise ValueError("Joint withdrawal result differs from the source roster")
    ids = {identity: index for index, identity in enumerate(identities)}
    ordered = sorted(claims, key=lambda c: (c.start, c.end, c.identity))
    roster = [(ids[c.identity], (c.start, c.end)) for c in ordered]
    witness = [ids[c.identity] for c in ordered if c.identity in result.withdrawn]
    lost = set(result.lost_years)
    phase_ordered_lost = [
        tick
        for lo, hi in reversed(phases)
        for tick in range(lo, hi + 1)
        if tick in lost
    ]
    return {
        "roster": roster,
        "phases": phases,
        "budget": result.budget,
        "claimed": len(result.lost_years),
        "pointwise": result.pointwise_vulnerable,
        "witness": witness,
        "lost": phase_ordered_lost,
    }


def check_joint_loss(
    claims: tuple[Claim, ...], result: JointWithdrawal, checker: Path
) -> None:
    """Check the maximum and one attaining withdrawal using the supplied executable."""
    from .temporal_support import _check_interval_batch

    _check_interval_batch(
        [_joint_request(claims, result)],
        checker,
        "SEAD joint withdrawal checker refused certificate",
    )


def retained_site_joint_loss(
    root: Path, source_site_id: str, budget: int, checker: Path
) -> dict[str, object]:
    """Check one retained site's common withdrawal optimum and witness."""
    from .temporal_support import SOURCE_HASHES, retained_site_claims

    site, roster = retained_site_claims(root, source_site_id)
    result = maximum_joint_loss(roster, budget)
    check_joint_loss(roster, result, checker)
    return {
        "site_uuid": site,
        "source_site_id": source_site_id,
        "source_sha256": dict(SOURCE_HASHES),
        "claim_count": len(roster),
        "budget": result.budget,
        "withdrawn_claim_ids": list(result.withdrawn),
        "lost_years_bp": list(result.lost_years),
        "maximum_lost_years": len(result.lost_years),
        "pointwise_vulnerable_years": result.pointwise_vulnerable,
        "candidates_examined": result.candidates_examined,
        "limitations": (
            "One common withdrawal set is applied to recorded integer-year support; "
            "it does not establish occupation, a hiatus or source authenticity. "
            "Source identity encoding and the executable remain caller assumptions."
        ),
    }
