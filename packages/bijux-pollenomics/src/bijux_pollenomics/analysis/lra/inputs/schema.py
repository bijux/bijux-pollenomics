"""Versioned exploratory request schema; scientific admission is a separate gate."""

from __future__ import annotations

from typing import Any

CALENDAR_AGE_TYPES = ("calendar_bp", "calibrated_bp")


def _object(
    properties: dict[str, Any], required: tuple[str, ...] | None = None
) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties if required is None else required),
        "additionalProperties": False,
    }


IDENTITY = {"type": "string", "minLength": 1, "pattern": r"^\S(?:.*\S)?$(?![\s\S])"}
NUMBER = {"type": "number"}
NONNEGATIVE = {"type": "number", "minimum": 0}
POLLEN_VECTOR = {"type": "array", "minItems": 1, "items": NONNEGATIVE}
POLLEN_DRAW_ROWS = {"type": "array", "minItems": 1, "items": POLLEN_VECTOR}
POLLEN_DRAW_TENSOR = {"type": "array", "minItems": 1, "items": POLLEN_DRAW_ROWS}
DIGEST = {"type": "string", "pattern": "^[0-9a-f]{64}$"}
INTERVAL = {"type": "array", "items": NUMBER, "minItems": 2, "maxItems": 2}
SAMPLE = _object(
    {
        "sample_id": IDENTITY,
        "site_id": IDENTITY,
        "raw_evidence_id": IDENTITY,
        "chronology_evidence_id": IDENTITY,
        "bin_id": IDENTITY,
        "age_type": {"enum": list(CALENDAR_AGE_TYPES)},
        "age_support_bp": {"type": "array", "items": INTERVAL, "minItems": 1},
        "coordinate": NUMBER,
        "counts": {
            "type": "array",
            "minItems": 1,
            "items": {"type": "integer", "minimum": 0},
        },
    }
)
BASIN = _object(
    {
        "site_type": {"enum": ["lake", "peatland"]},
        "diameter_m": {"type": "number", "exclusiveMinimum": 0},
        "geometry_evidence_id": IDENTITY,
    }
)
POLLEN = _object(
    {
        "samples": {"type": "array", "items": SAMPLE, "minItems": 1},
        "basin": BASIN,
    }
)
# LandClim II includes Filipendula at 0.006 m/s; validation binds this range
# to the named analytical GPM profile before the numerical engine is invoked.
PARAMETER = _object(
    {
        "taxon": IDENTITY,
        "fallspeed_m_s": {"type": "number", "minimum": 0.006, "maximum": 0.15},
        "ppe": {"type": "number", "exclusiveMinimum": 0},
        "ppe_sd": NONNEGATIVE,
    }
)
EVIDENCE = _object(
    {
        "evidence_id": IDENTITY,
        "role": {
            "enum": [
                "raw_snapshot",
                "chronology",
                "geometry",
                "taxa",
                "parameters",
                "dependency_lock",
                "decision",
            ]
        },
        "path": IDENTITY,
        "sha256": DIGEST,
    }
)
RING = _object(
    {
        "inner_m": NONNEGATIVE,
        "outer_m": NONNEGATIVE,
        "mean_m": NONNEGATIVE,
        "ring_area_m2": {"type": "number", "exclusiveMinimum": 0},
        "terrestrial_area_m2": NONNEGATIVE,
        "geometry_evidence_id": IDENTITY,
    }
)

REGIONAL_AXIS_SCHEMA = _object(
    {
        "schema_version": {"const": "regional-cover-axis.v1"},
        "relationship": {"enum": ["mutually_exclusive", "overlapping", "unresolved"]},
        "coverage": {"enum": ["exhaustive", "partial", "unknown"]},
        "mean_population": {"enum": ["identical_replicates", "unverified"]},
        "replicate_values": {"enum": ["exact_parts", "unverified"]},
        "whole_basis": {"enum": ["common_nonnegative_total", "unverified"]},
        "mean_rounding": {"const": "nearest_decimal"},
        "mean_decimal_places": {"type": "integer", "minimum": 0, "maximum": 12},
        "taxonomy_evidence_id": IDENTITY,
        "decision_evidence_id": IDENTITY,
    },
    (
        "schema_version",
        "relationship",
        "coverage",
        "mean_population",
        "replicate_values",
        "whole_basis",
        "taxonomy_evidence_id",
        "decision_evidence_id",
    ),
)

REQUEST_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://bijux.io/bijux-pollenomics/schemas/lra-request.v1.json",
    **_object(
        {
            "schema_version": {"const": "lra-request.v1"},
            "purpose": {"const": "exploratory"},
            "data_kind": {"enum": ["synthetic", "source_observations"]},
            "method_profile": {
                "enum": [
                    "disqover-0.9.14-source-compatible",
                    "ring-taxon-preserving",
                    "unrounded-reveals-analytical-v1",
                    "ordered-radial-analytical-v1",
                    "ordered-radial-optimized-v1",
                ]
            },
            "operation": {"enum": ["reveals", "love", "lra", "series"]},
            "pollen_unit": {"const": "count"},
            "taxa": {
                "type": "array",
                "items": IDENTITY,
                "minItems": 1,
                "uniqueItems": True,
            },
            "regional_cover_axis": REGIONAL_AXIS_SCHEMA,
            "regional": POLLEN,
            "local": POLLEN,
            "parameters": {"type": "array", "items": PARAMETER, "minItems": 1},
            "rings": {"type": "array", "items": RING, "minItems": 1},
            "temporal_matching": _object(
                {
                    "rule": {"const": "declared_bin_stationarity"},
                    "decision_evidence_id": IDENTITY,
                    "bins": {
                        "type": "array",
                        "minItems": 1,
                        "items": _object(
                            {
                                "bin_id": IDENTITY,
                                "younger_bp": NUMBER,
                                "older_bp": NUMBER,
                            }
                        ),
                    },
                }
            ),
            "configuration": _object(
                {
                    "reveals": {"type": "object"},
                    "love": {"type": "object"},
                    "seed": {"type": "integer", "minimum": 0},
                    "couple_regional_draws": {"type": "boolean"},
                    "series_seed_profile": {
                        "enum": ["position-v1", "coordinate-rational-sha256-v1"]
                    },
                    "radial_support_contract": _object(
                        {
                            "mode": {
                                "enum": [
                                    "matched-radii-v1",
                                    "named-radii-comparison-v1",
                                ]
                            },
                            "local_origin_id": IDENTITY,
                            "regional_origin_id": IDENTITY,
                            "decision_id": IDENTITY,
                            "comparison_id": IDENTITY,
                            "interpretation": IDENTITY,
                        },
                        (
                            "mode",
                            "local_origin_id",
                            "regional_origin_id",
                            "decision_id",
                        ),
                    ),
                    "joint_ppe_draws": {
                        "type": "array",
                        "minItems": 1,
                        "items": {"type": "array", "minItems": 1, "items": NUMBER},
                    },
                    "regional_pollen_draws": POLLEN_DRAW_TENSOR,
                    "regional_pollen_contract": {
                        "enum": ["fixed-total-counts-v1", "percentage-composition-v1"]
                    },
                    "local_pollen_draws": {
                        "oneOf": [POLLEN_DRAW_ROWS, POLLEN_DRAW_TENSOR]
                    },
                    "local_pollen_contract": {
                        "enum": ["fixed-total-counts-v1", "percentage-composition-v1"]
                    },
                },
                (),
            ),
            "evidence": {"type": "array", "items": EVIDENCE, "minItems": 1},
            "versions": _object(
                {
                    "taxonomy": IDENTITY,
                    "parameters": IDENTITY,
                    "geometry": IDENTITY,
                    "chronology": IDENTITY,
                    "binning": IDENTITY,
                }
            ),
            "uncertainty_omissions": {
                "type": "array",
                "items": IDENTITY,
                "uniqueItems": True,
            },
            "exclusions": {
                "type": "array",
                "items": _object({"sample_id": IDENTITY, "reason_code": IDENTITY}),
            },
        },
        (
            "schema_version",
            "purpose",
            "data_kind",
            "method_profile",
            "operation",
            "pollen_unit",
            "taxa",
            "regional",
            "temporal_matching",
            "parameters",
            "configuration",
            "evidence",
            "versions",
            "uncertainty_omissions",
            "exclusions",
        ),
    ),
}
