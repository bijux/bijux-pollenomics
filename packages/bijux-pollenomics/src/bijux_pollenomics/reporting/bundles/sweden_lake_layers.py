from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from ..context.points import build_external_point_layer
from .sweden_lake_inputs import SwedenLakeInputs

__all__ = ["build_sweden_lake_atlas_layers"]

_SCENARIO_KEYS = (
    "aggregate",
    "consensus",
    "fieldwork_shortlist",
    "radius_10km",
    "radius_20km",
    "radius_30km",
    "radius_40km",
    "radius_50km",
)

_LAYER_METADATA = {
    "aggregate": (
        "sweden-lake-aggregate-top40",
        "Sweden lake aggregate top 40",
        "Aggregate",
    ),
    "consensus": (
        "sweden-lake-consensus-top40",
        "Sweden lake consensus top 40",
        "Consensus",
    ),
    "fieldwork_shortlist": (
        "sweden-lake-fieldwork-shortlist",
        "Sweden lake fieldwork shortlist",
        "Fieldwork shortlist",
    ),
    "radius_10km": (
        "sweden-lake-10km-top40",
        "Sweden lake 10 km top 40",
        "10 km",
    ),
    "radius_20km": (
        "sweden-lake-20km-top40",
        "Sweden lake 20 km top 40",
        "20 km",
    ),
    "radius_30km": (
        "sweden-lake-30km-top40",
        "Sweden lake 30 km top 40",
        "30 km",
    ),
    "radius_40km": (
        "sweden-lake-40km-top40",
        "Sweden lake 40 km top 40",
        "40 km",
    ),
    "radius_50km": (
        "sweden-lake-50km-top40",
        "Sweden lake 50 km top 40",
        "50 km",
    ),
}


def build_sweden_lake_atlas_layers(
    *,
    version: str,
    staging_output_dir: Path,
    published_output_dir: Path,
    lake_inputs: SwedenLakeInputs | None = None,
) -> list[dict[str, object]]:
    """Build optional Nordic atlas layers from the published Sweden lake packet."""
    if lake_inputs is None:
        scenario_csv_path = _find_sweden_scenario_csv(
            version=version,
            staging_output_dir=staging_output_dir,
            published_output_dir=published_output_dir,
        )
        if scenario_csv_path is None:
            return []
        registry_csv_path = _find_sweden_registry_csv(
            version=version,
            staging_output_dir=staging_output_dir,
            published_output_dir=published_output_dir,
        )
        grouped_rows = _load_grouped_scenario_rows(
            scenario_csv_path, registry_csv_path=registry_csv_path
        )
        traceability_reference = _build_traceability_reference(
            version=version,
            staging_output_dir=staging_output_dir,
            published_output_dir=published_output_dir,
        )
    else:
        lake_inputs.validate_version(version)
        if lake_inputs.scenario is None:
            return []
        scenario_csv_path = Path(lake_inputs.scenario.name)
        scenario_rows = list(
            csv.DictReader(
                io.StringIO(lake_inputs.scenario.content.decode("utf-8"), newline="")
            )
        )
        registry_rows = (
            list(
                csv.DictReader(
                    io.StringIO(
                        lake_inputs.registry.content.decode("utf-8"), newline=""
                    )
                )
            )
            if lake_inputs.registry is not None
            else None
        )
        grouped_rows = _group_scenario_rows(scenario_rows, registry_rows=registry_rows)
        traceability_reference = (
            lake_inputs.traceability.name
            if lake_inputs.traceability is not None
            else ""
        )
    point_layers: list[dict[str, object]] = []
    for scenario_key in _SCENARIO_KEYS:
        rows = grouped_rows.get(scenario_key, [])
        if not rows:
            continue
        feature_collection = _build_feature_collection(
            rows=rows,
            scenario_key=scenario_key,
        )
        layer = build_external_point_layer(
            feature_collection,
            source_path=scenario_csv_path,
        )
        layer["default_enabled"] = False
        if lake_inputs is not None:
            layer["lake_input_sha256"] = lake_inputs.identity()
        if traceability_reference:
            layer["traceability_reference"] = traceability_reference
        point_layers.append(layer)
    return point_layers


def _find_sweden_scenario_csv(
    *,
    version: str,
    staging_output_dir: Path,
    published_output_dir: Path,
) -> Path | None:
    filename = f"sweden_lake_evidence_richness_{version}_scenarios.csv"
    search_roots = (
        staging_output_dir,
        *staging_output_dir.parents,
        published_output_dir,
        *published_output_dir.parents,
    )
    seen: set[Path] = set()
    for root in search_roots:
        candidate = Path(root)
        if candidate in seen:
            continue
        seen.add(candidate)
        for scoped_path in (
            candidate / "countries" / "sweden" / filename,
            candidate / "report" / "countries" / "sweden" / filename,
        ):
            if scoped_path.is_file():
                return scoped_path
    return None


def _build_traceability_reference(
    *,
    version: str,
    staging_output_dir: Path,
    published_output_dir: Path,
) -> str:
    filename = f"sweden_lake_evidence_richness_{version}.md"
    search_roots = (
        staging_output_dir,
        *staging_output_dir.parents,
        published_output_dir,
        *published_output_dir.parents,
    )
    seen: set[Path] = set()
    for root in search_roots:
        candidate = Path(root)
        if candidate in seen:
            continue
        seen.add(candidate)
        for scoped_path in (
            candidate / "countries" / "sweden" / filename,
            candidate / "report" / "countries" / "sweden" / filename,
        ):
            if scoped_path.is_file():
                return scoped_path.name
    return ""


def _load_grouped_scenario_rows(
    scenario_csv_path: Path,
    *,
    registry_csv_path: Path | None,
) -> dict[str, list[dict[str, str]]]:
    with scenario_csv_path.open(newline="", encoding="utf-8") as handle:
        scenario_rows = list(csv.DictReader(handle))
    registry_rows = None
    if registry_csv_path is not None:
        with registry_csv_path.open(newline="", encoding="utf-8") as handle:
            registry_rows = list(csv.DictReader(handle))
    return _group_scenario_rows(scenario_rows, registry_rows=registry_rows)


def _group_scenario_rows(
    scenario_rows: list[dict[str, str]], *, registry_rows: list[dict[str, str]] | None
) -> dict[str, list[dict[str, str]]]:
    grouped_rows: dict[str, list[dict[str, str]]] = {key: [] for key in _SCENARIO_KEYS}
    for row in scenario_rows:
        scenario_key = str(row.get("scenario_key", "")).strip()
        rank = _parse_int(row.get("rank", ""))
        if scenario_key not in grouped_rows or rank is None or rank > 40:
            continue
        grouped_rows[scenario_key].append(row)
    for rows in grouped_rows.values():
        rows.sort(key=lambda row: int(row["rank"]))
    if registry_rows is not None:
        grouped_rows["consensus"] = _rank_consensus_rows(registry_rows)
    return grouped_rows


def _find_sweden_registry_csv(
    *,
    version: str,
    staging_output_dir: Path,
    published_output_dir: Path,
) -> Path | None:
    filename = f"sweden_lake_evidence_richness_{version}_registry.csv"
    search_roots = (
        staging_output_dir,
        *staging_output_dir.parents,
        published_output_dir,
        *published_output_dir.parents,
    )
    seen: set[Path] = set()
    for root in search_roots:
        candidate = Path(root)
        if candidate in seen:
            continue
        seen.add(candidate)
        for scoped_path in (
            candidate / "countries" / "sweden" / filename,
            candidate / "report" / "countries" / "sweden" / filename,
        ):
            if scoped_path.is_file():
                return scoped_path
    return None


def _rank_consensus_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    rows.sort(
        key=lambda row: (
            -int(row["scenario_top20_presence_count"]),
            float(row["scenario_mean_rank"] or 10_000),
            int(row["aggregate_rank"]),
            row["lake_label"],
        )
    )
    consensus_rows: list[dict[str, str]] = []
    for rank, row in enumerate(rows[:40], start=1):
        consensus_row = dict(row)
        consensus_row["scenario_key"] = "consensus"
        consensus_row["scenario_label"] = "Consensus"
        consensus_row["radius_km"] = ""
        consensus_row["rank"] = str(rank)
        consensus_row["score"] = row["scenario_top20_presence_count"]
        consensus_rows.append(consensus_row)
    return consensus_rows


def _build_feature_collection(
    *,
    rows: list[dict[str, str]],
    scenario_key: str,
) -> dict[str, object]:
    layer_key, layer_label, scenario_label = _LAYER_METADATA[scenario_key]
    features = []
    for row in rows:
        latitude = float(row["latitude"])
        longitude = float(row["longitude"])
        lake_area = _parse_float(row.get("lake_area_km2", ""))
        sampling_fit = _parse_float(row.get("lake_sampling_fit", ""))
        temporal_evidence = _parse_temporal_evidence(row)
        for evidence in temporal_evidence or (None,):
            evidence_record = (
                str(evidence.get("source_record", "")).strip()
                if evidence is not None
                else ""
            )
            if evidence is not None and evidence_record:
                component = evidence.get("temporal_component_key")
                if isinstance(component, str) and component:
                    evidence_record = f"{evidence_record}:{component}"
            features.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [longitude, latitude],
                    },
                    "properties": {
                        "source": "bijux-pollenomics",
                        "layer_key": layer_key,
                        "layer_label": layer_label,
                        "category": "Lake evidence candidate",
                        "country": "Sweden",
                        "record_id": (
                            f"{row['lake_token']}:{evidence_record}"
                            if evidence_record
                            else row["lake_token"]
                        ),
                        "name": row["lake_label"],
                        "geometry_type": "Point",
                        "subtitle": "Optional Sweden lake ranking overlay",
                        "description": (
                            row.get("ambiguity_note", "").strip()
                            or "Published Sweden lake ranking candidate."
                        ),
                        "source_url": row.get("google_maps_url", "").strip(),
                        "record_count": 1,
                        "media_links": [],
                        "popup_rows": [
                            {"label": "Scenario", "value": scenario_label},
                            {"label": "Scenario rank", "value": row["rank"]},
                            {
                                "label": "Scenario score",
                                "value": _format_score(row["score"]),
                            },
                            {
                                "label": "Aggregate rank",
                                "value": row.get("aggregate_rank", "").strip()
                                or "Not available",
                            },
                            {
                                "label": "Aggregate score",
                                "value": _format_score(row.get("aggregate_score", "")),
                            },
                            {
                                "label": "Coordinates",
                                "value": f"{latitude:.6f}, {longitude:.6f}",
                            },
                            {
                                "label": "Lake registry id",
                                "value": row.get("lake_registry_id", "").strip()
                                or "Not available",
                            },
                            {
                                "label": "Lake area",
                                "value": (
                                    f"{lake_area:.3f} km²"
                                    if lake_area is not None
                                    else "Not available"
                                ),
                            },
                            {
                                "label": "Sampling posture",
                                "value": row.get("lake_sampling_posture", "").strip()
                                or "Not available",
                            },
                            {
                                "label": "Sampling fit",
                                "value": (
                                    f"{sampling_fit:.4f}"
                                    if sampling_fit is not None
                                    else "Not available"
                                ),
                            },
                            {
                                "label": "Sampling readiness",
                                "value": row.get(
                                    "lake_sampling_readiness_posture", ""
                                ).strip()
                                or "Evidence unavailable",
                            },
                            {
                                "label": "Sampling evidence still required",
                                "value": row.get(
                                    "lake_sampling_missing_inputs", ""
                                ).strip()
                                or "Not recorded",
                            },
                            {
                                "label": "Sampling notes",
                                "value": row.get("lake_sampling_notes", "").strip()
                                or "Not available",
                            },
                            {
                                "label": "Identity diagnostics",
                                "value": row.get("ambiguity_flags", "").strip()
                                or "No explicit identity warning.",
                            },
                            {
                                "label": "Identity note",
                                "value": row.get("ambiguity_note", "").strip()
                                or "No explicit identity warning.",
                            },
                            {
                                "label": "Scenario top-20 presence count",
                                "value": row.get(
                                    "scenario_top20_presence_count", ""
                                ).strip()
                                or "0",
                            },
                            {
                                "label": "Scenario top-20 labels",
                                "value": row.get("scenario_top20_labels", "").strip()
                                or "None",
                            },
                            *_temporal_popup_rows(evidence),
                        ],
                        **_temporal_properties(evidence),
                    },
                }
            )
    return {"type": "FeatureCollection", "features": features}


def _parse_temporal_evidence(row: dict[str, str]) -> tuple[dict[str, object], ...]:
    for field_name in ("temporal_context_evidence", "direct_pollen_temporal_evidence"):
        payload = row.get(field_name, "").strip()
        if not payload:
            continue
        decoded = json.loads(payload)
        if not isinstance(decoded, list) or not all(
            isinstance(item, dict) for item in decoded
        ):
            raise ValueError(f"{field_name} must be a JSON list of objects")
        if decoded:
            return tuple(decoded)
    return ()


def _temporal_properties(
    evidence: dict[str, object] | None,
) -> dict[str, object]:
    if evidence is None:
        return {
            "time_start_bp": None,
            "time_end_bp": None,
            "time_mean_bp": None,
            "time_label": "Chronology unresolved",
            "temporal_semantics": {
                "comparability_posture": "unresolved",
                "comparison_note": (
                    "The lake identity remains visible, but no numeric direct or "
                    "nearby contextual interval supports time filtering."
                ),
            },
        }
    return {
        "time_start_bp": evidence.get("time_start_bp"),
        "time_end_bp": evidence.get("time_end_bp"),
        "time_mean_bp": evidence.get("time_mean_bp"),
        "time_label": str(evidence.get("time_label", "")).strip(),
        "temporal_semantics": evidence.get("temporal_semantics", {}),
    }


def _temporal_popup_rows(
    evidence: dict[str, object] | None,
) -> list[dict[str, str]]:
    if evidence is None:
        return [{"label": "Temporal support", "value": "No numeric temporal context"}]
    time_label = str(evidence.get("time_label", "")).strip()
    if not time_label:
        time_label = f"{evidence.get('time_start_bp')}–{evidence.get('time_end_bp')} BP"
    return [
        {
            "label": "Temporal support",
            "value": (
                f"{time_label} ({str(evidence.get('evidence_role', 'direct_lake_evidence')).replace('_', ' ')})"
            ),
        },
        {
            "label": "Temporal source",
            "value": str(evidence.get("source_record", "")).strip(),
        },
        {
            "label": "Context records",
            "value": str(evidence.get("record_count", 1)),
        },
        {
            "label": "Context radius",
            "value": (
                f"{evidence.get('context_radius_km')} km"
                if evidence.get("context_radius_km") is not None
                else "Direct lake evidence"
            ),
        },
    ]


def _parse_float(value: str) -> float | None:
    stripped = value.strip()
    if not stripped:
        return None
    return float(stripped)


def _parse_int(value: str) -> int | None:
    stripped = value.strip()
    if not stripped:
        return None
    return int(stripped)


def _format_score(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        return "Not available"
    return f"{float(stripped):.4f}"
