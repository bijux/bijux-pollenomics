from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from bijux_pollenomics.analysis.propagation.candidates import (
    CandidateSiteContext,
    CandidateSiteScore,
    build_ranking_profiles,
    resolve_ranking_profile,
    score_candidate_site,
)

from ...adna.domain.locality import locality_group_key, locality_sample_intervals
from ...collection.contracts.models import ContextPointRecord
from ...collection.contracts.occurrence_chronology import occurrence_support_intervals
from ...core import haversine_km
from ...core.temporal_semantics import (
    BpInterval,
    closed_bp_intervals_overlap,
)

__all__ = [
    "CandidateSensitivityReport",
    "CandidateSensitivityRow",
    "build_candidate_context",
    "build_ranking_sensitivity_report",
    "rank_localities",
    "temporal_overlap",
]

if TYPE_CHECKING:
    from ...reporting.models import LocalitySummary


@dataclass(frozen=True)
class CandidateSensitivityRow:
    """Rank movement for one locality across alternate ranking profiles."""

    locality: str
    locality_token: str
    baseline_profile: str
    baseline_rank: int
    profile_ranks: dict[str, int]
    profile_statuses: dict[str, str]
    max_rank_shift: int
    recommendation_ready_profiles: tuple[str, ...]
    locality_namespace: str = ""
    locality_group_key: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "locality": self.locality,
            "locality_token": self.locality_token,
            "locality_namespace": self.locality_namespace,
            "locality_group_key": list(self.locality_group_key),
            "baseline_profile": self.baseline_profile,
            "baseline_rank": self.baseline_rank,
            "profile_ranks": self.profile_ranks,
            "profile_statuses": self.profile_statuses,
            "max_rank_shift": self.max_rank_shift,
            "recommendation_ready_profiles": list(self.recommendation_ready_profiles),
        }


@dataclass(frozen=True)
class CandidateSensitivityReport:
    """Machine-readable comparison of candidate order under alternate profiles."""

    schema_version: str
    baseline_profile: str
    compared_profiles: tuple[str, ...]
    rows: tuple[CandidateSensitivityRow, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "baseline_profile": self.baseline_profile,
            "compared_profiles": list(self.compared_profiles),
            "rows": [row.as_dict() for row in self.rows],
        }


def temporal_overlap(
    locality: LocalitySummary, context_point: ContextPointRecord
) -> bool:
    """Compare actual sample-owned supports, preserving gaps in display coverage."""
    context_intervals = _admitted_context_intervals(context_point)
    return any(
        closed_bp_intervals_overlap(interval, context_interval)
        for _, interval in locality_sample_intervals(locality)
        for context_interval in context_intervals
    )


def _admitted_context_intervals(point: ContextPointRecord) -> tuple[BpInterval, ...]:
    """Use dated member supports rather than site, sequence or locality coverage."""
    return occurrence_support_intervals(
        source_layer_key=point.layer_key,
        temporal_semantics=point.temporal_semantics,
        time_start_bp=point.time_start_bp,
        time_end_bp=point.time_end_bp,
        occurrence_supports=point.occurrence_supports,
    )


def build_candidate_context(
    locality: LocalitySummary,
    context_points: Iterable[ContextPointRecord],
    *,
    co_located_localities: Iterable[LocalitySummary] | None = None,
    radius_km: float = 25.0,
) -> CandidateSiteContext:
    """Aggregate direct and contextual evidence for one candidate locality anchor."""
    direct_evidence = tuple(
        sorted(
            co_located_localities or (locality,),
            key=lambda item: (
                -(item.sample_count),
                item.species_latin_name,
                item.source_family,
                item.locality_token,
            ),
        )
    )
    if any(
        locality_group_key(item) != locality_group_key(locality)
        for item in direct_evidence
    ):
        raise ValueError("Conflicting identities for locality anchor")
    known_latitudes = {
        item.latitude for item in direct_evidence if item.latitude is not None
    }
    known_longitudes = {
        item.longitude for item in direct_evidence if item.longitude is not None
    }
    if len(known_latitudes) > 1 or len(known_longitudes) > 1:
        raise ValueError("Conflicting coordinates for locality anchor")
    anchor = next(
        (
            item
            for item in direct_evidence
            if item.latitude is not None and item.longitude is not None
        ),
        direct_evidence[0],
    )
    nearby_context_points = 0
    time_aware_context_points = 0
    temporal_overlap_points = 0
    nearest_context_distance_km: float | None = None
    nearby_context_layers: set[str] = set()
    distance_by_coordinate: dict[tuple[float, float], float] = {}
    anchor_latitude = anchor.latitude
    anchor_longitude = anchor.longitude
    for point in _distinct_context_points(context_points):
        if anchor_latitude is None or anchor_longitude is None:
            continue
        coordinate = (point.latitude, point.longitude)
        distance_km = distance_by_coordinate.get(coordinate)
        if distance_km is None:
            distance_km = haversine_km(
                latitude_a=anchor_latitude,
                longitude_a=anchor_longitude,
                latitude_b=point.latitude,
                longitude_b=point.longitude,
            )
            distance_by_coordinate[coordinate] = distance_km
        if (
            nearest_context_distance_km is None
            or distance_km < nearest_context_distance_km
        ):
            nearest_context_distance_km = distance_km
        if distance_km <= radius_km:
            nearby_context_points += 1
            nearby_context_layers.add(point.layer_key)
            if _admitted_context_intervals(point):
                time_aware_context_points += 1
            if any(temporal_overlap(evidence, point) for evidence in direct_evidence):
                temporal_overlap_points += 1
    return CandidateSiteContext(
        locality=anchor,
        direct_evidence=direct_evidence,
        nearby_context_points=nearby_context_points,
        nearby_context_layer_count=len(nearby_context_layers),
        time_aware_context_points=time_aware_context_points,
        temporal_overlap_points=temporal_overlap_points,
        nearest_context_distance_km=round(nearest_context_distance_km, 4)
        if nearest_context_distance_km is not None
        else None,
    )


def _distinct_context_points(
    context_points: Iterable[ContextPointRecord],
) -> tuple[ContextPointRecord, ...]:
    by_owner: dict[tuple[str, ...], ContextPointRecord] = {}
    for point in context_points:
        owner = (point.source, point.layer_key, point.record_id)
        if any(not field.strip() for field in owner):
            raise ValueError(
                "Ranking context requires a source, layer and native record ID"
            )
        evidence = point.source_record or {}
        epoch_fields = []
        for field in ("source_release", "source_build_id"):
            value = evidence.get(field)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"Ranking context has an invalid {field}")
            epoch_fields.append(value or "")
        key = (*owner, *epoch_fields)
        previous = by_owner.setdefault(key, point)
        if previous != point:
            raise ValueError(
                f"Conflicting ranking context for source record {point.record_id}"
            )
    return tuple(by_owner.values())


def rank_localities(
    localities: Iterable[LocalitySummary],
    context_points: Iterable[ContextPointRecord],
    *,
    radius_km: float = 25.0,
    profile_name: str = "atlas_exploration",
) -> list[CandidateSiteScore]:
    """Rank grouped locality anchors against context layers under one profile."""
    points = tuple(context_points)
    contexts = _build_grouped_contexts(localities, points, radius_km=radius_km)
    return _rank_contexts(contexts, profile_name=profile_name)


def _rank_contexts(
    contexts: tuple[CandidateSiteContext, ...], *, profile_name: str
) -> list[CandidateSiteScore]:
    """Score precomputed locality contexts under one ranking profile."""
    profile = resolve_ranking_profile(profile_name)
    scores = [score_candidate_site(context, profile=profile) for context in contexts]
    return sorted(
        scores,
        key=lambda score: (
            _ranking_status_order(score.ranking_status),
            -score.total_score,
            score.locality,
        ),
    )


def build_ranking_sensitivity_report(
    localities: Iterable[LocalitySummary],
    context_points: Iterable[ContextPointRecord],
    *,
    radius_km: float = 25.0,
    baseline_profile_name: str = "atlas_exploration",
    compared_profiles: tuple[str, ...] | None = None,
) -> CandidateSensitivityReport:
    """Compare an explicit unique profile selection containing the baseline.

    None selects the supported defaults. An empty selection, duplicate or unknown
    name, or a missing baseline is refused before building or scoring contexts.
    """
    profile_names = _validate_profile_selection(
        baseline_profile_name, compared_profiles
    )
    points = tuple(context_points)
    contexts = _build_grouped_contexts(localities, points, radius_km=radius_km)
    results_by_profile = {
        profile_name: _rank_contexts(contexts, profile_name=profile_name)
        for profile_name in profile_names
    }
    expected_keys = {locality_group_key(context.locality) for context in contexts}
    indexes = {
        profile_name: _index_profile_scores(scores, profile_name, expected_keys)
        for profile_name, scores in results_by_profile.items()
    }
    baseline_scores = results_by_profile[baseline_profile_name]
    rows: list[CandidateSensitivityRow] = []
    for baseline_rank, baseline_score in enumerate(baseline_scores, start=1):
        profile_ranks: dict[str, int] = {}
        profile_statuses: dict[str, str] = {}
        recommendation_ready_profiles: list[str] = []
        owner_key = baseline_score.locality_group_key
        for profile_name, index in indexes.items():
            rank, score = index[owner_key]
            profile_ranks[profile_name] = rank
            profile_statuses[profile_name] = score.ranking_status
            if score.sampling_recommendation_ready:
                recommendation_ready_profiles.append(profile_name)
        max_rank_shift = (
            max(abs(baseline_rank - rank) for rank in profile_ranks.values())
            if profile_ranks
            else 0
        )
        rows.append(
            CandidateSensitivityRow(
                locality=baseline_score.locality,
                locality_token=baseline_score.locality_token,
                locality_namespace=baseline_score.locality_namespace,
                locality_group_key=owner_key,
                baseline_profile=baseline_profile_name,
                baseline_rank=baseline_rank,
                profile_ranks=profile_ranks,
                profile_statuses=profile_statuses,
                max_rank_shift=max_rank_shift,
                recommendation_ready_profiles=tuple(
                    sorted(recommendation_ready_profiles)
                ),
            )
        )
    return CandidateSensitivityReport(
        schema_version="candidate-site-sensitivity.v1",
        baseline_profile=baseline_profile_name,
        compared_profiles=tuple(profile_names),
        rows=tuple(rows),
    )


def _validate_profile_selection(
    baseline: str, compared: tuple[str, ...] | None
) -> tuple[str, ...]:
    """Resolve profile declarations before any contextual evidence is consumed."""
    resolve_ranking_profile(baseline)
    names = (
        tuple(profile.profile_name for profile in build_ranking_profiles())
        if compared is None
        else compared
    )
    if not names:
        raise ValueError("At least one ranking profile is required")
    if len(names) != len(set(names)):
        raise ValueError("Ranking profile names must be unique")
    for name in names:
        resolve_ranking_profile(name)
    if baseline not in names:
        raise ValueError("The baseline ranking profile must be selected")
    return names


def _index_profile_scores(
    scores: list[CandidateSiteScore],
    profile_name: str,
    expected_keys: set[tuple[str, ...]],
) -> dict[tuple[str, ...], tuple[int, CandidateSiteScore]]:
    """Index one ordered score population without changing its ranks or ties."""
    indexed: dict[tuple[str, ...], tuple[int, CandidateSiteScore]] = {}
    for rank, score in enumerate(scores, start=1):
        key = score.locality_group_key
        if score.profile_name != profile_name:
            raise ValueError("Scored ranking profile differs from its selected profile")
        if key in indexed:
            raise ValueError("Ranking profile contains duplicate locality owners")
        indexed[key] = (rank, score)
    if indexed.keys() != expected_keys:
        raise ValueError(
            "Ranking profile locality owners differ from the context population"
        )
    return indexed


def _build_grouped_contexts(
    localities: Iterable[LocalitySummary],
    context_points: tuple[ContextPointRecord, ...],
    *,
    radius_km: float,
) -> tuple[CandidateSiteContext, ...]:
    grouped: dict[tuple[str, ...], list[LocalitySummary]] = defaultdict(list)
    for locality in localities:
        grouped[locality_group_key(locality)].append(locality)

    contexts: list[CandidateSiteContext] = []
    for token in sorted(grouped):
        evidence = tuple(
            sorted(
                grouped[token],
                key=lambda item: (
                    -(item.sample_count),
                    item.species_latin_name,
                    item.source_family,
                    item.locality_token,
                ),
            )
        )
        contexts.append(
            build_candidate_context(
                evidence[0],
                context_points,
                co_located_localities=evidence,
                radius_km=radius_km,
            )
        )
    return tuple(contexts)


def _ranking_status_order(value: str) -> int:
    order = {
        "ranked": 0,
        "downgraded": 1,
        "refused": 2,
    }
    return order.get(value, 3)
