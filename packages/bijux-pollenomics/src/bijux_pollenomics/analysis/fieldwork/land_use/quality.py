"""LandClim quality admission for fieldwork synthesis values."""

from __future__ import annotations

from collections.abc import Callable, Mapping
import math
from typing import Any, cast

from ....reporting.modeled_context.contracts import (
    PANGAEA_DATASET_ID,
    PANGAEA_UNAVAILABLE_PUBLICATION_POSTURE,
    PANGAEA_ZERO_MASS_PUBLICATION_POSTURE,
)
from ....reporting.modeled_context.metric_families import EXACT_TAXON_KEYS
from ....reporting.modeled_context.publication_projection import (
    project_modeled_context_layers,
)

QUALITY_CLASSES = frozenset({"high", "low", "no_pollen_data"})
MODELED_METRIC_KEYS = ("ET", "ST", "OL", "AL", "GL", "Cerealia.t", "Secale")
AVAILABLE_POSTURE = "available"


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
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value < 0
        ):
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
