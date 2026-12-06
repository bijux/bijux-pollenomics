"""Exploratory REVEALS with explicit point-age membership."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from .schema import REQUEST_SCHEMA

POINT_REVEALS_SCHEMA: dict[str, Any] = deepcopy(REQUEST_SCHEMA)
POINT_REVEALS_SCHEMA["$id"] = (
    "https://bijux.io/bijux-pollenomics/schemas/lra-point-reveals-request.v1.json"
)
POINT_REVEALS_SCHEMA["properties"]["schema_version"] = {
    "const": "lra-point-reveals-request.v1"
}
POINT_REVEALS_SCHEMA["properties"]["operation"] = {"const": "reveals"}
_sample = POINT_REVEALS_SCHEMA["properties"]["regional"]["properties"]["samples"][
    "items"
]
del _sample["properties"]["age_support_bp"]
_sample["properties"]["age_points_bp"] = {
    "type": "array",
    "items": {"type": "number"},
    "minItems": 1,
}
_sample["properties"]["age_bounds_status"] = {"enum": ["not_reported", "reported"]}
_sample["properties"]["reported_age_bounds_bp"] = {
    "type": "array",
    "items": {
        "type": "array",
        "items": {"type": "number"},
        "minItems": 2,
        "maxItems": 2,
    },
    "minItems": 1,
}
_sample["allOf"] = [
    {
        "if": {"properties": {"age_bounds_status": {"const": "reported"}}},
        "then": {"required": ["reported_age_bounds_bp"]},
        "else": {"not": {"required": ["reported_age_bounds_bp"]}},
    }
]
_sample["properties"]["native_source"] = {
    "type": "object",
    "properties": {
        "provider": {"const": "neotoma"},
        "dataset_id": {"type": "integer", "minimum": 1},
        "collection_unit_id": {"type": "integer", "minimum": 1},
        "chronology_id": {"type": "integer", "minimum": 1},
        "sample_ids": {
            "type": "array",
            "items": {"type": "integer", "minimum": 1},
            "minItems": 1,
            "uniqueItems": True,
        },
        "taxon_ids": {
            "type": "array",
            "items": {"type": "integer", "minimum": 1},
            "minItems": 1,
            "uniqueItems": True,
        },
        "full_pollen_nisp": {"type": "integer", "minimum": 1},
    },
    "required": [
        "provider",
        "dataset_id",
        "collection_unit_id",
        "chronology_id",
        "sample_ids",
        "taxon_ids",
        "full_pollen_nisp",
    ],
    "additionalProperties": False,
}
_sample["required"].remove("age_support_bp")
_sample["required"].extend(["age_points_bp", "age_bounds_status"])
