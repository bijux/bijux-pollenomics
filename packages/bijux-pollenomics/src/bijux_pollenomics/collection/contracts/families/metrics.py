from __future__ import annotations

from collections.abc import Mapping
from contextlib import suppress
import json
import math
from pathlib import Path


def _coverage_metrics(
    output_root: Path,
    counts: Mapping[str, int | None],
    source_key: str,
    *,
    governed_metrics: Mapping[str, int | None] | None,
) -> dict[str, int | None]:
    if governed_metrics is not None:
        return dict(governed_metrics)
    if source_key == "landclim":
        return {
            "landclim_site_count": counts.get("landclim_site_count"),
            "landclim_grid_cell_count": counts.get("landclim_grid_cell_count"),
            "landclim_temporal_grid_feature_count": counts.get(
                "landclim_temporal_grid_feature_count"
            ),
        }
    if source_key == "neotoma":
        return {"neotoma_point_count": counts.get("neotoma_point_count")}
    if source_key == "sead":
        return {"sead_point_count": counts.get("sead_point_count")}
    if source_key == "aadr":
        return {"aadr_file_count": counts.get("aadr_file_count")}
    if source_key == "animal_adna":
        return _animal_adna_metrics(output_root)
    if source_key in {"empd2", "nfi"}:
        from .reference_sources.metrics import reference_source_metrics

        return reference_source_metrics(output_root, source_key)
    return {}


def retained_coverage_counts(
    output_root: Path, *, version: str
) -> dict[str, int | None]:
    """Count available retained populations; absent or malformed inputs are unknown."""
    from ...sources.aadr.materialization.inputs import (
        count_validated_aadr_release_panels,
    )

    root = Path(output_root)
    try:
        aadr_count = count_validated_aadr_release_panels(root, version)
    except (OSError, UnicodeError, ValueError, RecursionError):
        aadr_count = None
    paths = {
        "landclim_site_count": "landclim/normalized/nordic_pollen_site_sequences.geojson",
        "landclim_grid_cell_count": "landclim/normalized/nordic_reveals_grid_cells.geojson",
        "landclim_temporal_grid_feature_count": "landclim/normalized/nordic_reveals_temporal_grid_cells.geojson",
        "neotoma_point_count": "neotoma/normalized/nordic_pollen_sites.geojson",
        "sead_point_count": "sead/normalized/nordic_environmental_sites.geojson",
    }
    return {
        "aadr_file_count": aadr_count,
        **{
            key: _retained_geojson_feature_count(root / path)
            for key, path in paths.items()
        },
    }


def _retained_geojson_feature_count(path: Path) -> int | None:
    def unique_members(items: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON member")
            result[key] = value
        return result

    def finite_float(text: str) -> float:
        value = float(text)
        if not math.isfinite(value):
            raise ValueError("nonfinite JSON number")
        return value

    def invalid_constant(_text: str) -> None:
        raise ValueError("nonfinite JSON constant")

    try:
        payload = json.loads(
            path.read_text(encoding="utf-8"),
            object_pairs_hook=unique_members,
            parse_float=finite_float,
            parse_constant=invalid_constant,
        )
    except (OSError, UnicodeError, ValueError, RecursionError):
        return None
    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
        return None
    features = payload.get("features")
    if not isinstance(features, list) or any(
        not isinstance(feature, dict) or feature.get("type") != "Feature"
        for feature in features
    ):
        return None
    return len(features)


def _geojson_feature_count(path: Path) -> int:
    if not path.is_file():
        return 0
    payload = json.loads(path.read_text(encoding="utf-8"))
    features = payload.get("features", [])
    if not isinstance(features, list):
        return 0
    return len(features)


def _animal_adna_metrics(output_root: Path) -> dict[str, int | None]:
    species_root = output_root / "adna" / "species"
    source_library_root = output_root / "adna" / "governance" / "source_library"
    truth_path = (
        output_root / "adna" / "governance" / "animal_sample_foundation_truth.json"
    )
    sample_count: int | None = None
    project_count: int | None = None
    truth: object = None
    try:
        truth = _read_animal_coverage_json(truth_path)
        summary = truth.get("summary") if isinstance(truth, dict) else None
        count = summary.get("sample_row_count") if isinstance(summary, dict) else None
        if type(count) is int and count >= 0:
            sample_count = count
    except (OSError, UnicodeError, ValueError, RecursionError):
        pass
    project_registry = source_library_root / "project_registry.json"
    try:
        payload = _read_animal_coverage_json(project_registry)
        rows = payload.get("rows") if isinstance(payload, dict) else None
        if isinstance(rows, list) and all(isinstance(row, dict) for row in rows):
            project_count = len(rows)
    except (OSError, UnicodeError, ValueError, RecursionError):
        pass
    species_count = None
    if sample_count is not None and project_count is not None:
        with suppress(OSError, UnicodeError, ValueError, RecursionError):
            species_count = _animal_species_coverage_count(species_root, truth)
    return {
        "animal_species_count": species_count,
        "animal_project_count": project_count,
        "animal_sample_count": sample_count,
    }


def _read_animal_coverage_json(path: Path) -> object:
    def unique(items: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate animal coverage JSON member")
            result[key] = value
        return result

    def invalid_constant(_text: str) -> None:
        raise ValueError("nonfinite animal coverage JSON value")

    def finite_float(text: str) -> float:
        value = float(text)
        if not math.isfinite(value):
            raise ValueError("nonfinite animal coverage JSON number")
        return value

    return json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=unique,
        parse_constant=invalid_constant,
        parse_float=finite_float,
    )


def _animal_species_coverage_count(species_root: Path, truth: object) -> int:
    """Count the truth roster only when each owned sample export agrees."""
    from ....adna.species.definitions import resolve_species_definition

    if (
        not isinstance(truth, dict)
        or truth.get("schema_version") != "animal-sample-foundation-truth.v1"
    ):
        raise ValueError("animal species truth is unavailable")
    summary = truth.get("summary")
    rows = truth.get("species_rows")
    if not isinstance(summary, dict) or not isinstance(rows, list):
        raise ValueError("animal species roster is unavailable")
    if type(summary.get("tracked_species_count")) is not int or summary[
        "tracked_species_count"
    ] != len(rows):
        raise ValueError("animal species roster count disagrees")
    seen: set[str] = set()
    total = 0
    for row in rows:
        if not isinstance(row, dict) or not isinstance(
            row.get("species_latin_name"), str
        ):
            raise ValueError("animal species identity is unavailable")
        species = resolve_species_definition(row["species_latin_name"])
        if row["species_latin_name"] != species.latin_name or species.slug in seen:
            raise ValueError("animal species identity is ambiguous")
        seen.add(species.slug)
        count = row.get("sample_row_count")
        if type(count) is not int or count < 0:
            raise ValueError("animal species sample count is invalid")
        payload = _read_animal_coverage_json(
            species_root / species.slug / "normalized" / "sample_records.json"
        )
        if (
            not isinstance(payload, dict)
            or payload.get("schema_version") != "adna-sample-record-export.v1"
            or payload.get("species_latin_name") != species.latin_name
        ):
            raise ValueError("animal species export identity disagrees")
        samples, refusals = payload.get("samples"), payload.get("sample_refusals")
        if (
            not isinstance(samples, list)
            or not all(isinstance(item, dict) for item in samples)
            or not isinstance(refusals, list)
            or not all(isinstance(item, dict) for item in refusals)
            or type(payload.get("admitted_sample_count")) is not int
            or payload["admitted_sample_count"] != len(samples)
            or len(samples) != count
            or type(payload.get("refused_sample_count")) is not int
            or payload["refused_sample_count"] != len(refusals)
        ):
            raise ValueError("animal species export count disagrees")
        total += count
    if (
        type(summary.get("sample_row_count")) is not int
        or summary["sample_row_count"] != total
    ):
        raise ValueError("animal species sample total disagrees")
    return len(rows)
