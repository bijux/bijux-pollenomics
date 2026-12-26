from __future__ import annotations

from collections.abc import Callable, Iterable
import json
from pathlib import Path
from typing import Any

from .models import _Target as Target
from .models import _with_registry_identity


def named_registry_details(context_root: Path) -> dict[str, dict[str, object]]:
    """Bind named lake decisions to exact current SVAR review identities."""
    review_path = (
        context_root / "svar" / "review" / "lake_candidate_registry_review.json"
    )
    features_path = (
        context_root / "svar" / "review" / "sweden_lake_candidate_registry.geojson"
    )
    if not review_path.exists() and not features_path.exists():
        return {}
    if not review_path.is_file() or not features_path.is_file():
        raise ValueError("Named SVAR review is incomplete")
    review = json.loads(review_path.read_text(encoding="utf-8"))
    features = json.loads(features_path.read_text(encoding="utf-8"))
    by_id: dict[str, dict[str, Any]] = {}
    for feature in features["features"]:
        properties = feature["properties"]
        record_id = properties["record_id"]
        if record_id in by_id:
            raise ValueError("Named SVAR registry ID is duplicated")
        by_id[record_id] = feature
    result: dict[str, dict[str, object]] = {}
    for row in review["named_targets"]:
        if row["registry_status"] != "matched":
            continue
        feature = by_id.get(row["registry_match"])
        if feature is None:
            raise ValueError("Named SVAR match has no source feature")
        source = feature["properties"]
        if source["source"] != "SMHI SVAR":
            raise ValueError("Named SVAR match has no source feature")
        name = row["requested_name"]
        if name in result:
            raise ValueError("Named SVAR target is duplicated")
        geometry = feature.get("geometry", {})
        coordinates = geometry.get("coordinates", [])
        if (
            geometry.get("type") != "Point"
            or not isinstance(coordinates, list)
            or len(coordinates) != 2
        ):
            raise ValueError("Named SVAR feature has invalid representative point")
        longitude, latitude = coordinates
        if any(
            isinstance(value, bool) or not isinstance(value, (int, float))
            for value in coordinates
        ):
            raise ValueError("Named SVAR feature has invalid representative point")
        result[name] = {
            "latitude": latitude,
            "longitude": longitude,
            "registry_id": source["record_id"],
            "registry_name": source["name"],
            "lake_area_km2": source["area_km2"],
            "source_url": source["source_url"],
        }
    return result


def bind_named_registry_rows(
    target_rows: list[dict[str, object]],
    named_registry: dict[str, dict[str, object]] | None,
) -> None:
    """Bind reviewed named lake IDs without replacing conflicting target identities."""
    if not named_registry:
        return
    for row in target_rows:
        if row["target_class"] != "registered_lake":
            continue
        match = named_registry.get(str(row["requested_name"]))
        if match is None:
            continue
        if row["registry_name"] != match["registry_name"] or (
            row["registry_id"] and row["registry_id"] != match["registry_id"]
        ):
            raise ValueError("Named lake differs from governed SVAR match")
        row["registry_id"] = match["registry_id"]
        row["lake_area_km2"] = match["lake_area_km2"]
        row["source_url"] = match["source_url"]


def synthesis_targets(
    lake_report: Any,
    *,
    governed_named_targets: tuple[Target, ...],
    target_type: type[Target],
) -> tuple[Target, ...]:
    ranked_targets = list(governed_named_targets)
    for assessment in lake_report.assessments:
        candidate = assessment.candidate
        registry_id = getattr(candidate, "lake_registry_id", "")
        if not isinstance(registry_id, str):
            raise ValueError("Ranked SVAR identity must be source text")
        ranked_targets.append(
            _with_registry_identity(
                target_type(
                    requested_name=candidate.lake_name,
                    registry_name=candidate.lake_name,
                    latitude=candidate.latitude,
                    longitude=candidate.longitude,
                    target_class="registered_lake",
                    lake_decision="include_lake_review",
                    decision_reason=(
                        "Ranked SVAR lake retained in the time-aware synthesis so the "
                        "published ranking and temporal comparison have the same scope."
                    ),
                    coordinate_source="official SVAR lake representative point",
                ),
                registry_id,
                "ranked",
            )
        )
    return tuple(ranked_targets)


def target_row(
    target: Target,
    *,
    lake_candidates: Iterable[Any],
    landclim_features: list[dict[str, object]],
    distance_km: Callable[..., float],
    context_report_url: str,
) -> dict[str, object]:
    matching_assessments = tuple(
        assessment
        for assessment in lake_candidates
        if getattr(target, "registry_id", "")
        and getattr(assessment.candidate, "lake_registry_id", "")
        == getattr(target, "registry_id", "")
    )
    if len(matching_assessments) > 1:
        raise ValueError("Ranked SVAR identity is duplicated")
    assessment = matching_assessments[0] if matching_assessments else None
    candidate = assessment.candidate if assessment is not None else None
    return {
        "requested_name": target.requested_name,
        "registry_name": target.registry_name,
        "target_class": target.target_class,
        "lake_decision": target.lake_decision,
        "decision_reason": (
            "Name-only lake target; SVAR identity has not been established."
            if target.target_class == "registered_lake"
            and not getattr(target, "registry_id", "")
            else target.decision_reason
        ),
        "latitude": target.latitude,
        "longitude": target.longitude,
        "coordinate_source": target.coordinate_source,
        "registry_id": getattr(target, "registry_id", ""),
        "registry_identity_status": (
            "resolved"
            if getattr(target, "registry_id", "")
            else "unresolved_name_only"
            if target.target_class == "registered_lake"
            else "not_applicable"
        ),
        "lake_area_km2": candidate.lake_area_km2 if candidate is not None else None,
        "lake_rank": assessment.aggregate_rank if assessment is not None else None,
        "sampling_readiness_posture": (
            candidate.lake_sampling_readiness_posture
            if candidate is not None
            else "unresolved_registry_identity"
            if target.target_class == "registered_lake"
            and not getattr(target, "registry_id", "")
            else "not_ranked"
            if target.target_class == "registered_lake"
            else "not_applicable"
        ),
        "source_url": (
            candidate.representative_source_url
            if candidate is not None
            else context_report_url
            if target.target_class == "archaeological_wetland_context"
            else ""
        ),
        "landclim_coverage_posture": (
            "covered_by_governed_grid" if landclim_features else "outside_governed_grid"
        ),
        "landclim_window_count": len(landclim_features),
    }
