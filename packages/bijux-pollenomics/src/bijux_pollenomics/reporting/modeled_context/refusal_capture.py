"""Source-derived modeled refusal identities and atlas correspondence."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from bijux_pollenomics.collection.sources.landclim.time_windows.atlas_source import (
    LandClimAtlasSourceCapture,
)

from .metric_families import EXACT_TAXON_KEYS


@dataclass(frozen=True)
class LandClimRefusalInventory:
    """An owned classification of source-identified modeled rows."""

    source: LandClimAtlasSourceCapture
    zero_mass_ids: frozenset[str]
    no_pollen_ids: frozenset[str]

    @property
    def records(self) -> dict[str, dict[str, Any]]:
        return self.source.records

    @property
    def receipt_sha256(self) -> str:
        return self.source.receipt_sha256

    def verify_sources(self) -> None:
        self.source.verify_sources()


def classify_landclim_refusals(
    source: LandClimAtlasSourceCapture,
) -> LandClimRefusalInventory:
    """Classify represented source rows before inspecting atlas presentation."""
    zero_mass = set()
    no_pollen = set()
    for identity, row in source.records.items():
        estimates = row["reconstruction_values"]
        if row["quality_class"] == "no_pollen_data":
            no_pollen.add(identity)
        elif all(
            type(estimates.get(key)) in (int, float) and estimates[key] == 0
            for key in EXACT_TAXON_KEYS
        ):
            zero_mass.add(identity)
    return LandClimRefusalInventory(source, frozenset(zero_mass), frozenset(no_pollen))


def has_modeled_rows(layers: Sequence[Mapping[str, object]]) -> bool:
    """Refuse modeled rows whose layer no longer carries their owner key."""
    from .contracts import LANDCLIM_TEMPORAL_LAYER_KEY, PANGAEA_DATASET_ID

    found = False
    for layer in layers:
        if layer.get("key") == LANDCLIM_TEMPORAL_LAYER_KEY:
            found = True
        geojson = layer.get("geojson")
        if not isinstance(geojson, Mapping):
            continue
        features = geojson.get("features")
        if not isinstance(features, list):
            continue
        for feature in features:
            if not isinstance(feature, Mapping) or not isinstance(
                feature.get("properties"), Mapping
            ):
                continue
            if feature["properties"].get("dataset_id") == PANGAEA_DATASET_ID:
                if layer.get("key") != LANDCLIM_TEMPORAL_LAYER_KEY:
                    raise ValueError("LandClim modeled source layer identity differs")
                found = True
    return found


def _same_scientific_value(actual: object, expected: object) -> bool:
    if isinstance(actual, bool) or isinstance(expected, bool):
        return type(actual) is type(expected) and actual == expected
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            _same_scientific_value(actual[key], expected[key]) for key in actual
        )
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(
            _same_scientific_value(left, right)
            for left, right in zip(actual, expected, strict=True)
        )
    return actual == expected


def verify_source_correspondence(
    capture: LandClimRefusalInventory, layers: Sequence[Mapping[str, object]]
) -> list[Mapping[str, object]]:
    """Reconcile retained projected rows against the independently replayed source."""
    from .contracts import (
        PANGAEA_UNAVAILABLE_PUBLICATION_POSTURE,
        PANGAEA_ZERO_MASS_PUBLICATION_POSTURE,
    )
    from .validation import model_features

    result = deepcopy(list(layers))
    has_modeled_rows(result)
    displayed = model_features(result)
    seen: set[str] = set()
    for feature in displayed:
        props = feature.properties
        identity = props.get("record_id")
        if (
            not isinstance(identity, str)
            or identity in seen
            or identity not in capture.records
        ):
            raise ValueError("LandClim displayed source identity differs")
        seen.add(identity)
        source = capture.records[identity]
        if not _same_scientific_value(feature.geometry, source["geometry"]) or any(
            not _same_scientific_value(props.get(field), source[field])
            for field in ("quality_class", "time_start_bp", "time_end_bp", "country")
        ):
            raise ValueError("LandClim displayed science differs from its source")
        posture = props.get("publication_value_posture")
        if posture is None:
            if any(
                not _same_scientific_value(props.get(field), source[field])
                for field in ("reconstruction_values", "standard_errors")
            ):
                raise ValueError("LandClim displayed science differs from its source")
            continue
        allowed = (
            posture == PANGAEA_ZERO_MASS_PUBLICATION_POSTURE
            and identity in capture.zero_mass_ids
        ) or (
            posture == PANGAEA_UNAVAILABLE_PUBLICATION_POSTURE
            and source["quality_class"] == "no_pollen_data"
        )
        if not allowed:
            raise ValueError("LandClim displayed refusal differs from its source")
        for field in ("reconstruction_values", "standard_errors"):
            values = props.get(field)
            if (
                not isinstance(values, dict)
                or set(values) != set(source[field])
                or any(value is not None for value in values.values())
            ):
                raise ValueError("LandClim displayed refusal values differ")
        if not isinstance(props, dict):
            raise ValueError("LandClim displayed properties must be mutable")
        props["reconstruction_values"] = deepcopy(source["reconstruction_values"])
        props["standard_errors"] = deepcopy(source["standard_errors"])
        del props["publication_value_posture"]
    if seen != set(capture.records):
        raise ValueError("LandClim displayed source membership differs")
    return result


def verify_rendered_refusals(
    capture: LandClimRefusalInventory, layers: Sequence[Mapping[str, object]]
) -> None:
    """Check rendered refusal membership against source-derived classification."""
    from .contracts import (
        PANGAEA_UNAVAILABLE_PUBLICATION_POSTURE,
        PANGAEA_ZERO_MASS_PUBLICATION_POSTURE,
    )
    from .validation import model_features

    try:
        verify_source_correspondence(capture, layers)
    except ValueError as error:
        raise ValueError(
            "LandClim rendered refusal inventory differs from its source"
        ) from error
    withheld = {
        feature.properties["record_id"]
        for feature in model_features(layers)
        if feature.properties.get("publication_value_posture")
        == PANGAEA_ZERO_MASS_PUBLICATION_POSTURE
    }
    unavailable = {
        feature.properties["record_id"]
        for feature in model_features(layers)
        if feature.properties.get("publication_value_posture")
        == PANGAEA_UNAVAILABLE_PUBLICATION_POSTURE
    }
    if withheld != capture.zero_mass_ids or unavailable != capture.no_pollen_ids:
        raise ValueError("LandClim rendered refusal inventory differs from its source")
