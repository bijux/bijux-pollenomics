"""Directly comparable REVEALS execution declarations in saved products."""

from __future__ import annotations

from collections.abc import Callable
import hashlib
import json
from pathlib import Path
from typing import Any

from ..engine.configuration_scalars import reveals_cutoff, reveals_iterations
from ..engine.labels import normalized_engine_enum


def validate_reveals_execution(
    scientific: dict[str, Any], request: dict[str, Any], *, regional_child: bool = False
) -> None:
    """Compare recorded execution fields without claiming typed input verification.

    Legacy envelopes without an algorithm declaration have no comparable engine
    witness. A typed parameter digest is not verified by these scalar comparisons.
    """
    if (
        request.get("operation") != "reveals" and not regional_child
    ) or "algorithm" not in scientific:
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
            value = config[key]
            if key == "region_cutoff_m":
                value = reveals_cutoff(value)
            elif key == "iterations":
                value = reveals_iterations(value)
            expected[key] = value
    for key, value in expected.items():
        found = actual.get(key)
        if key == "region_cutoff_m" and type(found) not in (int, float):
            raise ValueError("REVEALS execution region_cutoff_m is not numeric")
        if key == "iterations" and type(found) is not int:
            raise ValueError("REVEALS execution iterations is not an integer")
        if key == "distance_weighting":
            found = normalized_engine_enum(found)
        if found != value or isinstance(found, bool) != isinstance(value, bool):
            raise ValueError(f"REVEALS execution {key} differs from request")


def validate_reveals_child(
    root: Path, request: dict[str, Any], read_json: Callable[[Path], Any]
) -> None:
    """Bind an available paired regional child to its declared parent identity.

    A historical parent that declares no child and has none retains its existing
    unverified status. A declared or supplied child must be complete and bound.
    """
    parent = read_json(root.parent / "run_manifest.json")
    if not isinstance(parent, dict) or not isinstance(parent.get("parameters"), dict):
        raise ValueError("Paired REVEALS parent identity is invalid")
    parameters = parent["parameters"]
    child_path = root / "run_manifest.json"
    declared = "regional_child_manifest_sha256" in parameters
    if not declared and not child_path.exists():
        return
    if not declared or not child_path.is_file():
        raise ValueError("Paired REVEALS child identity is unavailable")
    child = read_json(child_path)
    if not isinstance(child, dict) or child.get("algorithm") != "REVEALS":
        raise ValueError("Paired REVEALS run identity is invalid")
    child = {key: value for key, value in child.items() if key != "generated_at_utc"}
    encoded = json.dumps(
        child,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()
    if (
        parameters["regional_child_manifest_sha256"]
        != hashlib.sha256(encoded).hexdigest()
    ):
        raise ValueError("Paired REVEALS child identity differs")
    validate_reveals_execution(child, request, regional_child=True)
