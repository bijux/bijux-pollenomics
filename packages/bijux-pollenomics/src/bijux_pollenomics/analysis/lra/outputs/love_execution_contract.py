"""Bind saved LOVE options and child runs to their execution identities."""

from __future__ import annotations

from collections.abc import Callable
import hashlib
import json
from pathlib import Path
from typing import Any

from ..engine.labels import normalized_engine_enum


def _run_identity(path: Path, read_json: Callable[[Path], Any]) -> dict[str, Any]:
    value = read_json(path)
    if not isinstance(value, dict):
        raise ValueError("Saved run manifest is invalid")
    return {key: item for key, item in value.items() if key != "generated_at_utc"}


def _run_digest(identity: dict[str, Any]) -> str:
    encoded = json.dumps(
        identity,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def _parameters(identity: dict[str, Any]) -> dict[str, Any]:
    parameters = identity.get("parameters")
    if not isinstance(parameters, dict):
        raise ValueError("Saved run parameters are invalid")
    return parameters


def validate_love_execution(
    directory: Path,
    root: Path,
    contract: dict[str, Any],
    payload: dict[str, Any],
    series_keys: dict[Path, str],
    read_json: Callable[[Path], Any],
) -> bool:
    """Check recorded run identities and explicit effective options, without recomputation."""
    operation = payload["operation"]
    local = _run_identity(root / "run_manifest.json", read_json)
    parameters = _parameters(local)
    if (directory / "scientific_manifest.json").is_file():
        outer = read_json(directory / "scientific_manifest.json")
        if not isinstance(outer, dict):
            raise ValueError("Saved scientific manifest is invalid")
        if operation == "love":
            if local != outer:
                raise ValueError(
                    "Saved LOVE run identity differs from scientific manifest"
                )
        else:
            parent = _run_identity(root.parent / "run_manifest.json", read_json)
            if _parameters(parent).get("local_child_manifest_sha256") != _run_digest(
                local
            ):
                raise ValueError(
                    "Saved LOVE child identity differs from paired manifest"
                )
            if operation == "lra" and parent != outer:
                raise ValueError(
                    "Saved paired run identity differs from scientific manifest"
                )
            if operation == "series":
                hashes = _parameters(outer).get("run_manifest_sha256")
                if not isinstance(hashes, dict) or hashes.get(
                    series_keys[root.parent]
                ) != _run_digest(parent):
                    raise ValueError(
                        "Saved paired run identity differs from series manifest"
                    )
    witnessed = (
        parameters.get("effective_options_contract") == "love-effective-options.v1"
    )
    if not witnessed:
        return False
    love = payload["configuration"]["love"]
    method = normalized_engine_enum(love.get("method", "analytical"))
    kernel_default = (
        "gpm neutral"
        if payload["schema_version"] == "lra-regional-draw-love-request.v1"
        else "lsm unstable"
    )
    expected = {
        "schema_version": "love-effective-options.v1",
        "method": method,
        "max_ring": int(love["max_ring"]),
        "distance_weighting": normalized_engine_enum(
            love.get("distance_weighting", kernel_default)
        ),
        "analytical_cover_policy": love.get(
            "analytical_cover_policy", "clip-and-renormalize"
        )
        if method == "analytical"
        else None,
        "optimized_output_policy": love.get(
            "optimized_output_policy", "source-compatible-v1"
        )
        if method == "optimized"
        else None,
    }
    actual = contract.get("effective_options")
    if (
        not isinstance(actual, dict)
        or type(actual.get("max_ring")) is not int
        or type(parameters.get("max_ring")) is not int
        or actual != expected
        or any(
            parameters.get(key) != expected[key]
            for key in (
                "method",
                "max_ring",
                "distance_weighting",
                "analytical_cover_policy"
                if method == "analytical"
                else "optimized_output_policy",
            )
        )
    ):
        raise ValueError(
            "Saved LOVE effective options differ from execution or request"
        )
    return True
