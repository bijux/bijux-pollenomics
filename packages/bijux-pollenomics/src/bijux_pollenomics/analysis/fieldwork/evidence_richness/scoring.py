"""Distance-band evidence metrics and scoring."""

from __future__ import annotations

from collections.abc import Sequence

from bijux_pollenomics.collection.contracts.models import ContextPointRecord
from bijux_pollenomics.core import (
    haversine_km,
)

from .models import (
    _SVAR_AGGREGATE_RADIUS_WEIGHTS,
    LakeEvidenceBandScore,
    LakeEvidenceCandidate,
    LakeEvidenceSourceAnchor,
    _DensityCell,
    _PointEvidence,
)
from .temporal import (
    _context_point_has_numeric_interval,
    _context_point_overlaps_any_human,
)

__all__ = []


def _distinct_owned_pollen_records(
    points: Sequence[tuple[str, ContextPointRecord | LakeEvidenceSourceAnchor]],
) -> tuple[tuple[str, ContextPointRecord | LakeEvidenceSourceAnchor], ...]:
    """Count projected source points once, refusing conflicting copies or owners.

    A source identifier can occur at multiple coordinates in the supplied
    projection. The coordinate distinguishes those point representations; it
    does not establish that they are distinct physical samples or basins.
    """
    records: dict[
        tuple[str, str, float, float],
        tuple[str, ContextPointRecord | LakeEvidenceSourceAnchor],
    ] = {}
    for owner, point in points:
        if isinstance(point, ContextPointRecord):
            identity = (point.layer_key, point.record_id)
        else:
            identity = (point.source_layer_key, point.source_record)
        if any(
            not isinstance(value, str) or not value.strip()
            for value in (owner, *identity)
        ):
            raise ValueError("Pollen record and lake ownership require identities")
        key = (*identity, point.latitude, point.longitude)
        previous = records.get(key)
        if previous is not None and previous != (owner, point):
            raise ValueError("Conflicting source record or pollen lake ownership")
        records[key] = (owner, point)
    return tuple(records.values())


def _validate_pollen_ownership(
    candidates: Sequence[LakeEvidenceCandidate],
    pollen_points: Sequence[ContextPointRecord] | None,
    pollen_lake_owners: Sequence[tuple[str, ContextPointRecord]] | None,
) -> None:
    if pollen_points is None:
        _distinct_owned_pollen_records(
            tuple(
                (other.lake_token, point)
                for other in candidates
                for point in other.supporting_source_points
            )
        )
    else:
        if pollen_points and pollen_lake_owners is None:
            raise ValueError(
                "Qualified pollen lake ownership is required for SVAR scoring"
            )
        _distinct_owned_pollen_records(pollen_lake_owners or ())


def _build_raw_band_metrics(
    candidate: LakeEvidenceCandidate,
    candidates: Sequence[LakeEvidenceCandidate],
    human_points: Sequence[_PointEvidence],
    animal_points: Sequence[_PointEvidence],
    sead_points: Sequence[ContextPointRecord],
    raa_cells: Sequence[_DensityCell],
    *,
    radius_km: int,
    pollen_points: Sequence[ContextPointRecord] | None = None,
    pollen_lake_owners: Sequence[tuple[str, ContextPointRecord]] | None = None,
    ownership_validated: bool = False,
) -> dict[str, int]:
    if not ownership_validated:
        _validate_pollen_ownership(candidates, pollen_points, pollen_lake_owners)
    nearby_human_points = tuple(
        point
        for point in human_points
        if haversine_km(
            latitude_a=candidate.latitude,
            longitude_a=candidate.longitude,
            latitude_b=point.latitude,
            longitude_b=point.longitude,
        )
        <= radius_km
    )
    if pollen_points is None:
        nearby_candidates = tuple(
            other
            for other in candidates
            if other.lake_token != candidate.lake_token
            and _distance_between_candidates(candidate, other) <= radius_km
        )
        nearby_pollen_lake_count = len(nearby_candidates)
        owned_pollen_points: tuple[
            tuple[str, ContextPointRecord | LakeEvidenceSourceAnchor], ...
        ] = tuple(
            (other.lake_token, point)
            for other in nearby_candidates
            for point in other.supporting_source_points
        )
        time_aware_pollen_site_count = sum(
            other.time_aware_direct_pollen_records > 0 for other in nearby_candidates
        )
        human_overlap_pollen_site_count = sum(
            any(
                _context_point_overlaps_any_human(point, nearby_human_points)
                for point in other.supporting_source_points
            )
            for other in nearby_candidates
        )
    else:
        owned_pollen_points = tuple(
            (owner, point)
            for owner, point in (pollen_lake_owners or ())
            if owner != candidate.lake_registry_id
            and haversine_km(
                latitude_a=candidate.latitude,
                longitude_a=candidate.longitude,
                latitude_b=point.latitude,
                longitude_b=point.longitude,
            )
            <= radius_km
        )
        nearby_pollen_points = tuple(point for _, point in owned_pollen_points)
        nearby_pollen_lake_count = len({owner for owner, _ in owned_pollen_points})
        time_aware_pollen_site_count = sum(
            1
            for point in nearby_pollen_points
            if _context_point_has_numeric_interval(point)
        )
        human_overlap_pollen_site_count = sum(
            1
            for point in nearby_pollen_points
            if _context_point_overlaps_any_human(point, nearby_human_points)
        )
    distinct_points = _distinct_owned_pollen_records(owned_pollen_points)
    dated_points = tuple(
        (owner, point)
        for owner, point in distinct_points
        if _context_point_has_numeric_interval(point)
    )
    overlapping_points = tuple(
        (owner, point)
        for owner, point in distinct_points
        if _context_point_overlaps_any_human(point, nearby_human_points)
    )
    human_localities: set[tuple[str, str] | int] = set()
    human_sample_count = 0
    for point in nearby_human_points:
        human_localities.add(point.source_locality_key or id(point))
        human_sample_count += point.sample_count
    animal_localities: set[tuple[str, str] | int] = set()
    animal_sample_count = 0
    for point in animal_points:
        if (
            haversine_km(
                latitude_a=candidate.latitude,
                longitude_a=candidate.longitude,
                latitude_b=point.latitude,
                longitude_b=point.longitude,
            )
            <= radius_km
        ):
            animal_localities.add(point.source_locality_key or id(point))
            animal_sample_count += point.sample_count
    human_locality_count = len(human_localities)
    animal_locality_count = len(animal_localities)
    nearby_sead_points = tuple(
        point
        for point in sead_points
        if haversine_km(
            latitude_a=candidate.latitude,
            longitude_a=candidate.longitude,
            latitude_b=point.latitude,
            longitude_b=point.longitude,
        )
        <= radius_km
    )
    sead_site_count = len(nearby_sead_points)
    time_aware_sead_site_count = sum(
        1 for point in nearby_sead_points if _context_point_has_numeric_interval(point)
    )
    human_overlap_sead_site_count = sum(
        1
        for point in nearby_sead_points
        if _context_point_overlaps_any_human(point, nearby_human_points)
    )
    raa_density_site_count = sum(
        cell.count
        for cell in raa_cells
        if _distance_to_density_cell(candidate, cell) <= radius_km
    )
    evidence_family_count = sum(
        1
        for has_evidence in (
            candidate.direct_pollen_signal > 0 or nearby_pollen_lake_count > 0,
            human_locality_count > 0,
            animal_locality_count > 0,
            sead_site_count > 0 or raa_density_site_count > 0,
        )
        if has_evidence
    )
    return {
        "nearby_pollen_lake_count": nearby_pollen_lake_count,
        "nearby_pollen_record_count": len(distinct_points),
        "time_aware_pollen_record_count": len(dated_points),
        "time_aware_pollen_lake_count": len({owner for owner, _ in dated_points}),
        "human_overlap_pollen_record_count": len(overlapping_points),
        "human_overlap_pollen_lake_count": len(
            {owner for owner, _ in overlapping_points}
        ),
        "time_aware_pollen_site_count": time_aware_pollen_site_count,
        "human_overlap_pollen_site_count": human_overlap_pollen_site_count,
        "human_adna_locality_count": human_locality_count,
        "human_adna_sample_count": human_sample_count,
        "domesticated_animal_locality_count": animal_locality_count,
        "domesticated_animal_sample_count": animal_sample_count,
        "sead_site_count": sead_site_count,
        "time_aware_sead_site_count": time_aware_sead_site_count,
        "human_overlap_sead_site_count": human_overlap_sead_site_count,
        "raa_density_site_count": raa_density_site_count,
        "evidence_family_count": evidence_family_count,
    }


def _build_band_maxima(
    raw_scores: dict[str, dict[int, dict[str, int]]],
    *,
    radius_km: int,
) -> dict[str, int]:
    keys = (
        "nearby_pollen_lake_count",
        "time_aware_pollen_site_count",
        "human_overlap_pollen_site_count",
        "human_adna_locality_count",
        "human_adna_sample_count",
        "domesticated_animal_locality_count",
        "domesticated_animal_sample_count",
        "sead_site_count",
        "time_aware_sead_site_count",
        "human_overlap_sead_site_count",
        "raa_density_site_count",
    )
    return {
        key: max(raw_scores[lake_token][radius_km][key] for lake_token in raw_scores)
        for key in keys
    }


def _distance_between_candidates(
    left: LakeEvidenceCandidate, right: LakeEvidenceCandidate
) -> float:
    return haversine_km(
        latitude_a=left.latitude,
        longitude_a=left.longitude,
        latitude_b=right.latitude,
        longitude_b=right.longitude,
    )


def _distance_to_density_cell(
    candidate: LakeEvidenceCandidate, cell: _DensityCell
) -> float:
    nearest_latitude = min(
        max(candidate.latitude, cell.min_latitude),
        cell.max_latitude,
    )
    nearest_longitude = min(
        max(candidate.longitude, cell.min_longitude),
        cell.max_longitude,
    )
    return haversine_km(
        latitude_a=candidate.latitude,
        longitude_a=candidate.longitude,
        latitude_b=nearest_latitude,
        longitude_b=nearest_longitude,
    )


def _weighted_band_metric(
    band_scores: Sequence[LakeEvidenceBandScore],
    metric_name: str,
) -> float:
    return round(
        sum(
            float(getattr(score, metric_name))
            * _SVAR_AGGREGATE_RADIUS_WEIGHTS.get(score.radius_km, 0.0)
            for score in band_scores
        ),
        4,
    )


def _sampling_priority_rank(sampling_posture: str) -> int:
    return {
        "sampling_lake_candidate": 0,
        "compact_lake_candidate": 1,
        "small_lake_review": 2,
        "sampling_not_scored": 3,
    }.get(sampling_posture, 4)


def _raa_band_priority(score: LakeEvidenceBandScore) -> tuple[bool, int]:
    count = score.raa_density_site_count
    return (count is None, -count if count is not None else 0)


def _raa_aggregate_priority(
    band_scores: Sequence[LakeEvidenceBandScore],
) -> tuple[bool, float]:
    counts = [score.raa_density_site_count for score in band_scores]
    if all(count is None for count in counts):
        return (True, 0.0)
    if any(count is None for count in counts):
        raise ValueError("RAÄ authority cannot differ across distance bands")
    weighted = sum(
        count * _SVAR_AGGREGATE_RADIUS_WEIGHTS.get(score.radius_km, 0.0)
        for score, count in zip(band_scores, counts, strict=True)
        if count is not None
    )
    return (False, -round(weighted, 4))


def _svar_band_priority_key(
    candidate: LakeEvidenceCandidate,
    band_score: LakeEvidenceBandScore,
) -> tuple[object, ...]:
    return (
        -band_score.human_adna_locality_count,
        -band_score.human_adna_sample_count,
        -candidate.direct_pollen_source_count,
        -candidate.time_aware_direct_pollen_records,
        -band_score.evidence_family_count,
        -band_score.sead_site_count,
        *_raa_band_priority(band_score),
        _sampling_priority_rank(
            candidate.lake_sampling_posture or "sampling_not_scored"
        ),
        -candidate.lake_sampling_fit,
        candidate.lake_label,
    )


def _svar_aggregate_priority_key(
    candidate: LakeEvidenceCandidate,
    band_scores: Sequence[LakeEvidenceBandScore],
) -> tuple[object, ...]:
    return (
        -_weighted_band_metric(band_scores, "human_adna_locality_count"),
        -_weighted_band_metric(band_scores, "human_adna_sample_count"),
        -candidate.direct_pollen_source_count,
        -candidate.time_aware_direct_pollen_records,
        -_weighted_band_metric(band_scores, "evidence_family_count"),
        -_weighted_band_metric(band_scores, "nearby_pollen_lake_count"),
        -_weighted_band_metric(band_scores, "sead_site_count"),
        *_raa_aggregate_priority(band_scores),
        _sampling_priority_rank(
            candidate.lake_sampling_posture or "sampling_not_scored"
        ),
        -candidate.lake_sampling_fit,
        candidate.lake_label,
    )


def _band_score_for_radius(
    band_scores: Sequence[LakeEvidenceBandScore],
    *,
    radius_km: int,
) -> LakeEvidenceBandScore:
    for score in band_scores:
        if score.radius_km == radius_km:
            return score
    raise ValueError(f"Missing band score for radius {radius_km}")
