"""Directly comparable REVEALS execution declarations in saved products."""

from __future__ import annotations

from typing import Any

from ..engine.labels import normalized_engine_enum


def validate_reveals_execution(
    scientific: dict[str, Any], request: dict[str, Any]
) -> None:
    """Compare recorded execution fields without claiming typed input verification.

    Legacy envelopes without an algorithm declaration have no comparable engine
    witness. A typed parameter digest is not verified by these scalar comparisons.
    """
    if request.get("operation") != "reveals" or "algorithm" not in scientific:
        return
    if (
        scientific.get("algorithm") != "REVEALS"
        or scientific.get("schema_version") != "1.0.0"
    ):
        raise ValueError("Unsupported REVEALS scientific manifest")
    actual = scientific.get("parameters")
    if not isinstance(actual, dict):
        raise ValueError("REVEALS scientific parameters are unavailable")
    basin = request["regional"]["basin"]
    config = request["configuration"].get("reveals", {})
    expected = {
        "basin_diameter_m": basin["diameter_m"],
        "basin_type": basin["site_type"],
        "distance_weighting": normalized_engine_enum(
            config.get("distance_weighting", "lsm unstable")
        ),
    }
    for key in ("region_cutoff_m", "iterations", "stochastic", "fall_speed_profile"):
        if key in config:
            expected[key] = config[key]
    for key, value in expected.items():
        found = actual.get(key)
        if key == "distance_weighting":
            found = normalized_engine_enum(found)
        if found != value or isinstance(found, bool) != isinstance(value, bool):
            raise ValueError(f"REVEALS execution {key} differs from request")
