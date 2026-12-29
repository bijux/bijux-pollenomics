from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from . import sead_context as sead_qualification
from . import spatial
from .interpretation import context_without_pollen
from .models import _Target, resolve_target_identities
from .quality import (
    AVAILABLE_POSTURE,
    QUALITY_CLASSES,
    modeled_values,
    unavailable_cereal_explanation,
    validate_landclim_source_rows,
)
from .targets import bind_named_registry_rows
from .vegetation import LAND_COVER_RULE, vegetation_proxy_fields


def build_synthesis(
    *,
    context_root: Path,
    lake_report: Any,
    human_localities: Iterable[Any],
    animal_localities: Iterable[Any],
    load_features: Callable[[Path], list[dict[str, object]]],
    synthesis_targets: Callable[[Any], tuple[_Target, ...]],
    target_landclim_features: Callable[
        [_Target, list[dict[str, object]]], list[dict[str, object]]
    ],
    target_row: Callable[..., dict[str, object]],
    overlapping_geojson_context: Callable[..., dict[str, int]],
    overlapping_human_context: Callable[..., dict[str, int]],
    overlapping_animal_context: Callable[..., dict[str, int]],
    number: Callable[[Any], float],
    cross_proxy_posture: Callable[..., str],
    dataset_id: str,
    context_radius_km: int,
    named_registry: dict[str, dict[str, object]] | None = None,
) -> dict[str, object]:
    human_localities = tuple(human_localities)
    animal_localities = tuple(animal_localities)
    landclim_features = load_features(
        context_root / "landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
    )
    validate_landclim_source_rows(landclim_features)
    sead_features = load_features(
        context_root / "sead" / "normalized" / "nordic_temporal_evidence.geojson"
    )
    lake_candidates = tuple(lake_report.assessments)
    targets = resolve_target_identities(synthesis_targets(lake_report), named_registry)
    for target in targets:
        spatial.require_target_coordinates(target)
    landclim_by_target = {
        target: target_landclim_features(target, landclim_features)
        for target in targets
    }
    for target, features in landclim_by_target.items():
        spatial.require_unique_grid_windows(target, features)
    target_rows = [
        target_row(
            target,
            lake_candidates=lake_candidates,
            landclim_features=landclim_by_target[target],
        )
        for target in targets
    ]
    for target, row in zip(targets, target_rows, strict=True):
        if getattr(target, "target_origin", "governed") == "governed":
            bind_named_registry_rows([row], named_registry)
    rows = []
    for target in targets:
        for feature in landclim_by_target[target]:
            properties: Any = feature["properties"]
            time_start_bp = int(properties["time_start_bp"])
            time_end_bp = int(properties["time_end_bp"])
            quality_class = properties.get("quality_class")
            if quality_class not in QUALITY_CLASSES:
                raise ValueError(
                    f"Unsupported LandClim quality_class: {quality_class!r}"
                )
            admitted_modeled_values, value_posture = modeled_values(
                properties,
                quality_class=quality_class,
                number=number,
            )
            sead_context = overlapping_geojson_context(
                target=target,
                features=sead_features,
                time_start_bp=time_start_bp,
                time_end_bp=time_end_bp,
            )
            human_context = overlapping_human_context(
                target=target,
                localities=human_localities,
                time_start_bp=time_start_bp,
                time_end_bp=time_end_bp,
            )
            animal_context = overlapping_animal_context(
                target=target,
                localities=animal_localities,
                time_start_bp=time_start_bp,
                time_end_bp=time_end_bp,
            )
            evergreen = admitted_modeled_values["ET"]
            summergreen = admitted_modeled_values["ST"]
            forest_cover = (
                None
                if evergreen is None or summergreen is None
                else round(evergreen + summergreen, 6)
            )
            if value_posture != AVAILABLE_POSTURE:
                proxy_posture = context_without_pollen(
                    sead_count=sead_context["record_count"],
                    human_count=human_context["locality_count"],
                    animal_count=animal_context["locality_count"],
                )
                cereal_posture = unavailable_cereal_explanation(quality_class)
            else:
                proxy_posture = cross_proxy_posture(
                    sead_count=sead_context["record_count"],
                    human_count=human_context["locality_count"],
                    animal_count=animal_context["locality_count"],
                )
                cereal_posture = (
                    "Cerealia.t and Secale are pollen-based reconstructed vegetation "
                    "cover estimates; they are "
                    "not observed crop acreage or proof of cultivation at the target"
                )
            rows.append(
                {
                    "target_name": target.requested_name,
                    "registry_id": getattr(target, "registry_id", ""),
                    "target_class": target.target_class,
                    "lake_decision": target.lake_decision,
                    "latitude": target.latitude,
                    "longitude": target.longitude,
                    "landclim_record_id": properties.get("record_id", ""),
                    "landclim_grid_record_id": properties.get(
                        "parent_grid_record_id", ""
                    ),
                    "time_start_bp": time_start_bp,
                    "time_end_bp": time_end_bp,
                    "time_mean_bp": properties.get("time_mean_bp"),
                    "time_label": properties.get("time_label", ""),
                    "quality_class": quality_class,
                    "landclim_value_posture": value_posture,
                    "forest_cover": forest_cover,
                    **vegetation_proxy_fields(
                        properties.get("reconstruction_values"),
                        available=value_posture == AVAILABLE_POSTURE,
                    ),
                    "evergreen_tree_cover": evergreen,
                    "summergreen_tree_cover": summergreen,
                    "open_land_cover": admitted_modeled_values["OL"],
                    "agricultural_land_cover": admitted_modeled_values["AL"],
                    "grassland_cover": admitted_modeled_values["GL"],
                    "cereal_type_pollen_cover": admitted_modeled_values["Cerealia.t"],
                    "rye_pollen_cover": admitted_modeled_values["Secale"],
                    "cereal_interpretation_posture": cereal_posture,
                    "sead_temporal_record_count_20km": sead_context["record_count"],
                    "sead_site_count_20km": sead_context["locality_count"],
                    **sead_qualification.sead_accounting_fields(sead_context),
                    "human_adna_locality_count_20km": human_context["locality_count"],
                    "human_adna_sample_count_20km": human_context["sample_count"],
                    "animal_adna_locality_count_20km": animal_context["locality_count"],
                    "animal_adna_sample_count_20km": animal_context["sample_count"],
                    "cross_proxy_posture": proxy_posture,
                }
            )
    rows.sort(
        key=lambda row: (
            row["target_name"],
            row["registry_id"],
            -int(row["time_end_bp"]),
            -int(row["time_start_bp"]),
        )
    )
    sead_exclusions = sead_qualification.sead_excluded_groups(sead_features)
    return {
        "schema_version": "sweden-land-use-synthesis.v2",
        "country": "Sweden",
        "temporal_direction": "oldest_to_present",
        "interval_semantics": "[younger_bp, older_bp]",
        "landclim_dataset_id": dataset_id,
        "landclim_source_url": "https://doi.org/10.1594/PANGAEA.937075",
        "context_radius_km": context_radius_km,
        "target_count": len(target_rows),
        "landclim_covered_target_count": sum(
            row["landclim_coverage_posture"] == "covered_by_governed_grid"
            for row in target_rows
        ),
        "landclim_uncovered_target_count": sum(
            row["landclim_coverage_posture"] == "outside_governed_grid"
            for row in target_rows
        ),
        "time_row_count": len(rows),
        "methodology": {
            "land_cover_rule": LAND_COVER_RULE,
            "cereal_rule": (
                "High- and low-quality rows retain published Cerealia.t and Secale "
                "pollen-based reconstructed vegetation cover in percent; "
                "No-pollen and zero-taxon-mass rows retain nulls. Legacy v2 fields "
                "cereal_type_pollen_cover and rye_pollen_cover name these modeled "
                "vegetation values, not pollen percentages. They are not observed "
                "crop acreage or proof of cultivation at the target."
            ),
            "temporal_join_rule": sead_qualification.TEMPORAL_JOIN_RULE,
            "target_coverage_rule": spatial.TARGET_COVERAGE_RULE,
            "interpretation_rule": (
                "Cross-proxy alignment is descriptive context. It does not identify a "
                "cause, migration route, farming event, or viable coring location."
            ),
        },
        "target_decisions": target_rows,
        "sead_excluded_groups": sead_exclusions,
        "rows": rows,
    }
