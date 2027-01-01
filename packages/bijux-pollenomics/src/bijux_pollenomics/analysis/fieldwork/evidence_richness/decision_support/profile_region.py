"""Exhaustively compare candidate ranks over an explicit finite profile region.

This consumes the maintained locality scorer, including its status, penalty,
clipping and rounded-score rules. It makes no claim over profiles not supplied.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import math

from bijux_pollenomics.adna.domain.locality import locality_group_key
from bijux_pollenomics.analysis.propagation.candidates import (
    CandidateSiteContext,
    CandidateSiteScore,
    score_candidate_site,
)
from bijux_pollenomics.analysis.propagation.candidates.profiles import (
    CandidateRankingProfile,
    ScoringWeights,
)

_STATUS_ORDER = {"ranked": 0, "downgraded": 1, "refused": 2}
_ZERO_WEIGHTS = ScoringWeights(0.0, 0.0, 0.0, 0.0)
Owner = tuple[str, ...]


@dataclass(frozen=True)
class RankWitness:
    """Competition rank and exact score under one listed preference profile."""

    profile: str
    rank: int
    status: str
    score: float


@dataclass(frozen=True)
class FiniteProfileRegion:
    """All evaluated ranks; each row is a jointly realized profile witness."""

    profile_names: tuple[str, ...]
    by_owner: dict[Owner, tuple[RankWitness, ...]]


def _common_policy(profile: CandidateRankingProfile) -> CandidateRankingProfile:
    return replace(
        profile, profile_name="", purpose="", warning="", weights=_ZERO_WEIGHTS
    )


def evaluate_profile_region(
    contexts: tuple[CandidateSiteContext, ...],
    profiles: tuple[CandidateRankingProfile, ...],
) -> FiniteProfileRegion:
    """Score every candidate jointly under every listed normalized profile.

    Competition ranks tie candidates with equal status and rounded score; the
    display name is not interpreted as additional scientific preference. The
    maintained display may assign distinct row numbers to such tied candidates.
    """
    if not contexts or not profiles:
        raise ValueError("candidate and finite profile regions must be nonempty")
    owners = tuple(locality_group_key(context.locality) for context in contexts)
    if len(set(owners)) != len(owners):
        raise ValueError("candidate locality ownership must be unique")
    if any(not profile.profile_name.strip() for profile in profiles) or len(
        {profile.profile_name for profile in profiles}
    ) != len(profiles):
        raise ValueError("profile names must be nonempty and unique")
    policy = _common_policy(profiles[0])
    if any(
        not math.isfinite(value) or value < 0
        for value in (policy.missingness_penalty_scale, policy.max_missingness_penalty)
    ):
        raise ValueError("penalty settings must be finite and nonnegative")
    for profile in profiles:
        if _common_policy(profile) != policy:
            raise ValueError(
                "status and penalty policies must be fixed across profiles"
            )
        weights = (
            profile.weights.evidence_density,
            profile.weights.chronology_alignment,
            profile.weights.species_diversity,
            profile.weights.contextual_support,
        )
        if any(
            not math.isfinite(weight) or weight < 0 for weight in weights
        ) or not math.isclose(math.fsum(weights), 1.0, rel_tol=0.0, abs_tol=1e-12):
            raise ValueError(
                "profile weights must be finite, nonnegative and sum to one"
            )
    records: dict[Owner, list[RankWitness]] = {owner: [] for owner in owners}
    for profile in profiles:
        scores = tuple(
            score_candidate_site(context, profile=profile) for context in contexts
        )
        for owner, score in zip(owners, scores, strict=True):
            key = _rank_key(score)
            rank = 1 + sum(_rank_key(other) < key for other in scores)
            records[owner].append(
                RankWitness(
                    profile.profile_name, rank, score.ranking_status, score.total_score
                )
            )
    return FiniteProfileRegion(
        profile_names=tuple(profile.profile_name for profile in profiles),
        by_owner={owner: tuple(witnesses) for owner, witnesses in records.items()},
    )


def _rank_key(score: CandidateSiteScore) -> tuple[int, float]:
    try:
        status = _STATUS_ORDER[score.ranking_status]
    except KeyError as error:
        raise ValueError("unknown maintained ranking status") from error
    if not math.isfinite(score.total_score):
        raise ValueError("candidate score must be finite")
    return status, -score.total_score


@dataclass(frozen=True)
class PairWitnesses:
    """Profiles witnessing each possible ordering of two candidate owners."""

    left_ahead: tuple[str, ...]
    right_ahead: tuple[str, ...]
    tied: tuple[str, ...]


def compare_owners(
    region: FiniteProfileRegion, left: Owner, right: Owner
) -> PairWitnesses:
    """Partition the complete listed region without independent pairwise extrema."""
    if left == right:
        raise ValueError("pair must contain two distinct locality owners")
    if left not in region.by_owner or right not in region.by_owner:
        raise ValueError("pair owner is absent from the evaluated region")
    left_rows, right_rows = region.by_owner[left], region.by_owner[right]
    if (
        tuple(row.profile for row in left_rows) != region.profile_names
        or tuple(row.profile for row in right_rows) != region.profile_names
    ):
        raise ValueError("profile witnesses do not cover the declared region")
    ahead: list[str] = []
    behind: list[str] = []
    tied: list[str] = []
    for a, b in zip(left_rows, right_rows, strict=True):
        if a.rank < b.rank:
            ahead.append(a.profile)
        elif a.rank > b.rank:
            behind.append(a.profile)
        else:
            tied.append(a.profile)
    return PairWitnesses(tuple(ahead), tuple(behind), tuple(tied))


def rank_extrema(
    region: FiniteProfileRegion, owner: Owner
) -> tuple[RankWitness, RankWitness]:
    """Return actual profiles attaining the best and worst represented ranks."""
    rows = region.by_owner.get(owner, ())
    if not rows or tuple(row.profile for row in rows) != region.profile_names:
        raise ValueError("owner lacks witnesses for the complete region")
    return min(rows, key=lambda row: row.rank), max(rows, key=lambda row: row.rank)


def simplex_grid(
    policy: CandidateRankingProfile, *, divisions: int
) -> tuple[CandidateRankingProfile, ...]:
    """Enumerate a bounded four-axis rational simplex grid with fixed policy.

    Each weight is an integer multiple of ``1 / divisions``. The resulting
    finite region is explicit; it does not enclose the continuous simplex.
    """
    if type(divisions) is not int or not 1 <= divisions <= 24:
        raise ValueError("grid divisions must be an integer between 1 and 24")
    profiles = []
    for density in range(divisions + 1):
        for chronology in range(divisions - density + 1):
            for diversity in range(divisions - density - chronology + 1):
                context = divisions - density - chronology - diversity
                name = f"weights-{density}-{chronology}-{diversity}-{context}-of-{divisions}"
                profiles.append(
                    replace(
                        policy,
                        profile_name=name,
                        weights=ScoringWeights(
                            density / divisions,
                            chronology / divisions,
                            diversity / divisions,
                            context / divisions,
                        ),
                    )
                )
    return tuple(profiles)
