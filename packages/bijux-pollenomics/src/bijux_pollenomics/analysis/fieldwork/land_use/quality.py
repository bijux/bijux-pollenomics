"""LandClim quality admission for fieldwork synthesis values."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
import math
from typing import Any, cast

from ....collection.sources.landclim.grid import grid_geometry_from_center
from ....reporting.modeled_context.contracts import (
    PANGAEA_DATASET_DOI,
    PANGAEA_DATASET_ID,
    PANGAEA_UNAVAILABLE_PUBLICATION_POSTURE,
    PANGAEA_WINDOWS_PRESENT_TO_OLDEST,
    PANGAEA_ZERO_MASS_PUBLICATION_POSTURE,
)
from ....reporting.modeled_context.metric_families import EXACT_TAXON_KEYS
from ....reporting.modeled_context.publication_projection import (
    project_modeled_context_layers,
)
from ....reporting.modeled_context.source_grid import PANGAEA_NORDIC_GRID_CENTERS
from ....reporting.modeled_context.validation import validate_model_row

QUALITY_CLASSES = frozenset({"high", "low", "no_pollen_data"})
MODELED_METRIC_KEYS = ("ET", "ST", "OL", "AL", "GL", "Cerealia.t", "Secale")
AVAILABLE_POSTURE = "available"


def validate_landclim_source_rows(features: Sequence[Mapping[str, Any]]) -> None:
    """Admit each source cell/window once before any spatial target selection."""
    windows = {
        label: (start, end) for label, start, end in PANGAEA_WINDOWS_PRESENT_TO_OLDEST
    }
    seen: dict[str, Mapping[str, Any]] = {}
    countries: dict[str, str] = {}
    for feature in features:
        properties = feature.get("properties")
        if not isinstance(properties, Mapping):
            raise ValueError("LandClim feature lacks properties")
        if properties.get("dataset_id") != PANGAEA_DATASET_ID:
            record_id = properties.get("record_id")
            if properties.get("source_url") == PANGAEA_DATASET_DOI or (
                isinstance(record_id, str)
                and record_id.strip().startswith(f"{PANGAEA_DATASET_ID}:")
            ):
                raise ValueError("LandClim source and dataset identities differ")
            continue
        geometry = feature.get("geometry")
        if not isinstance(geometry, Mapping):
            raise ValueError("LandClim source geometry is missing")
        if any(
            type(properties.get(key)) is not int
            for key in ("time_start_bp", "time_end_bp")
        ):
            raise ValueError("LandClim source window bounds must be integers")
        if (
            properties.get("publication_value_posture")
            == PANGAEA_ZERO_MASS_PUBLICATION_POSTURE
        ):
            raise ValueError("LandClim zero-mass source inputs are unavailable")
        admitted = validate_model_row(
            properties, expected_windows=windows, geometry=geometry
        )
        previous = seen.get(admitted.record_id)
        if previous is not None:
            disposition = "identical" if previous == feature else "contradictory"
            raise ValueError(f"LandClim source cell/window {disposition} duplicate")
        seen[admitted.record_id] = feature
        center = PANGAEA_NORDIC_GRID_CENTERS.get(admitted.parent_grid_record_id)
        if center is None:
            raise ValueError("LandClim source grid center is unavailable")
        expected_geometry: Any = grid_geometry_from_center(*center)["coordinates"]
        expected_identity = (
            tuple(sorted(tuple(p) for p in expected_geometry[0][:-1])),
        )
        if admitted.geometry_identity != expected_identity:
            raise ValueError("LandClim source grid geometry differs from its center")
        previous_country = countries.setdefault(
            admitted.parent_grid_record_id, admitted.country
        )
        if previous_country != admitted.country:
            raise ValueError("LandClim source grid country differs across windows")


def modeled_values(
    properties: Mapping[str, object],
    *,
    quality_class: str,
    number: Callable[[Any], float],
) -> tuple[dict[str, float | None], str]:
    """Apply the atlas availability rule before selecting synthesis metrics."""
    if quality_class == "no_pollen_data":
        return dict.fromkeys(
            MODELED_METRIC_KEYS
        ), PANGAEA_UNAVAILABLE_PUBLICATION_POSTURE
    reconstruction = properties.get("reconstruction_values")
    if not isinstance(reconstruction, Mapping):
        raise ValueError("LandClim modeled values must be a mapping")
    for key in EXACT_TAXON_KEYS:
        value = reconstruction.get(key)
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(
                f"LandClim taxon {key} must be a finite nonnegative number"
            )
    if properties.get("dataset_id") != PANGAEA_DATASET_ID:
        raise ValueError("LandClim dataset identity differs")
    layer = project_modeled_context_layers(
        [{"geojson": {"features": [{"properties": properties}]}}]
    )[0]
    projected = cast(dict[str, Any], layer["geojson"])["features"][0]["properties"]
    posture = projected.get("publication_value_posture", AVAILABLE_POSTURE)
    if posture == PANGAEA_ZERO_MASS_PUBLICATION_POSTURE:
        return dict.fromkeys(MODELED_METRIC_KEYS), posture
    values: dict[str, float | None] = {}
    for key in MODELED_METRIC_KEYS:
        raw_value = reconstruction.get(key)
        if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
            raise ValueError(f"LandClim {key} must be a finite numeric value")
        numeric = number(raw_value)
        if not math.isfinite(numeric):
            raise ValueError(f"LandClim {key} must be a finite numeric value")
        values[key] = numeric
    return values, AVAILABLE_POSTURE


def unavailable_cereal_explanation(quality_class: str) -> str:
    if quality_class == "no_pollen_data":
        return (
            "The source quality class reports no pollen data for this cell and "
            "window; reconstructed vegetation cover values are unavailable."
        )
    return (
        "The 31-taxon source vector has zero mass; reconstructed "
        "vegetation cover values are unavailable."
    )


__all__ = ["MODELED_METRIC_KEYS", "QUALITY_CLASSES", "modeled_values"]
