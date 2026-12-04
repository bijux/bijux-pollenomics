"""Publication projection for source-modeled context values."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
import math
from typing import cast

from ...core.geospatial.geojson import JsonObject, as_mapping, feature_list
from .contracts import (
    PANGAEA_DATASET_ID,
    PANGAEA_UNAVAILABLE_PUBLICATION_POSTURE,
    PANGAEA_ZERO_MASS_PUBLICATION_POSTURE,
)
from .metric_families import EXACT_TAXON_KEYS, PANGAEA_METRIC_KEYS
from .validation import require_quality_class

_VALUE_FIELDS = ("reconstruction_values", "standard_errors")


def project_modeled_context_layers(
    polygon_layers: Sequence[Mapping[str, object]],
) -> list[JsonObject]:
    """Project caller-supplied rows without authenticating their source.

    Preprojected zero-mass claims lack the inputs needed to recheck that posture
    and are refused. Source-declared no-pollen projections remain idempotent.
    """
    projected = deepcopy(list(polygon_layers))
    for layer in projected:
        geojson = as_mapping(layer.get("geojson"))
        if geojson is None:
            continue
        for feature in feature_list(geojson):
            properties = as_mapping(feature.get("properties"))
            if properties is None or properties.get("dataset_id") != PANGAEA_DATASET_ID:
                continue
            quality = require_quality_class(
                properties.get("quality_class"),
                record_id=str(properties.get("record_id", "PANGAEA modeled row")),
            )
            posture = properties.get("publication_value_posture")
            if posture == PANGAEA_ZERO_MASS_PUBLICATION_POSTURE:
                raise ValueError(
                    "Zero-mass publication posture requires unprojected source values"
                )
            source_estimates = as_mapping(properties.get("reconstruction_values"))
            zero_mass = (
                quality != "no_pollen_data"
                and source_estimates is not None
                and all(
                    type(source_estimates.get(key)) in (int, float)
                    and source_estimates[key] == 0
                    for key in EXACT_TAXON_KEYS
                )
            )
            if quality != "no_pollen_data" and not zero_mass:
                continue
            if (
                zero_mass
                and source_estimates is not None
                and any(
                    type(value) not in (int, float) or value != 0
                    for value in source_estimates.values()
                )
            ):
                raise ValueError(
                    "Zero-mass source row has inconsistent aggregate estimates"
                )
            if zero_mass:
                source_errors = as_mapping(properties.get("standard_errors"))
                if source_estimates is None or set(source_estimates) != set(
                    PANGAEA_METRIC_KEYS
                ):
                    raise ValueError("Zero-mass source estimate axis differs")
                if source_errors is None or set(source_errors) != set(
                    PANGAEA_METRIC_KEYS
                ):
                    raise ValueError("Zero-mass source standard error axis differs")
                if any(
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(value)
                    or value < 0
                    for value in source_errors.values()
                ):
                    raise ValueError("Zero-mass source standard error is invalid")
            mutable_properties = dict(properties)
            for field in _VALUE_FIELDS:
                source_values = as_mapping(properties.get(field))
                if source_values is None:
                    raise ValueError(f"PANGAEA unavailable row lacks a {field} mapping")
                mutable_properties[field] = {
                    str(metric): None for metric in source_values
                }
            mutable_properties["publication_value_posture"] = (
                PANGAEA_UNAVAILABLE_PUBLICATION_POSTURE
                if quality == "no_pollen_data"
                else PANGAEA_ZERO_MASS_PUBLICATION_POSTURE
            )
            cast(dict[str, object], feature)["properties"] = mutable_properties
    return [dict(layer) for layer in projected]


__all__ = ["project_modeled_context_layers"]
