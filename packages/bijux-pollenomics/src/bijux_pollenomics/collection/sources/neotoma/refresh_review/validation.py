from __future__ import annotations

from collections.abc import Mapping
import json
from pathlib import Path, PurePosixPath
import re
from typing import Any, cast

from .baseline_state import invalid_value_description


def write_atomic(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError(f"Neotoma review output cannot use symlinks: {path}")
    candidate = path.parent / f".{path.name}.candidate"
    if candidate.exists() or candidate.is_symlink():
        raise FileExistsError(f"Neotoma review candidate path exists: {candidate}")
    try:
        with candidate.open("xb") as stream:
            stream.write(content)
        candidate.replace(path)
    finally:
        if candidate.exists():
            candidate.unlink()


def read_regular_file(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Neotoma review input is not a regular file: {path}")
    return path.read_bytes()


def json_object(
    content: bytes, label: str, *, json_module: Any = json
) -> dict[str, object]:
    try:
        payload = json_module.loads(content)
    except (UnicodeDecodeError, json_module.JSONDecodeError) as error:
        raise ValueError(f"Invalid JSON for {label}") from error
    if not isinstance(payload, dict):
        raise ValueError(f"JSON must be an object for {label}")
    return payload


def mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError(f"Expected object for {label}")
    return value


def required_text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Expected non-empty text for {label}")
    return value


def non_negative_integer(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"Expected non-negative integer for {label}")
    return value


def safe_filename(value: str) -> str:
    candidate = PurePosixPath(value)
    if len(candidate.parts) != 1 or value in {"", ".", ".."}:
        raise ValueError(f"Unsafe Neotoma raw filename: {value!r}")
    return value


def safe_public_path(value: str) -> str:
    candidate = PurePosixPath(value)
    if not value or candidate.is_absolute() or ".." in candidate.parts:
        raise ValueError(f"Unsafe Neotoma public path: {value!r}")
    return candidate.as_posix()


def canonical_json(payload: object, *, json_module: Any = json) -> bytes:
    return cast(
        bytes,
        (
            json_module.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)
            + "\n"
        ).encode("utf-8"),
    )


def same_json(left: object, right: object) -> bool:
    """Distinguish JSON scalar types, including boolean and integer."""
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
        right, sort_keys=True, allow_nan=False
    )


def present_at_path(value: Mapping[str, object], path: str) -> bool:
    current: object = value
    for part in path.split("."):
        if not isinstance(current, Mapping) or part not in current:
            return False
        current = current[part]
    return True


def validate_producer_fields(value: Mapping[str, object], label: str) -> None:
    """Refuse present values the baseline producer cannot emit."""
    identity = value.get("identity")
    schemas = value.get("schemas")
    artifacts = value.get("input_artifacts")
    if isinstance(identity, Mapping):
        for key, entry in identity.items():
            if key == "raw_generated_on" and entry is None:
                continue
            if key in {
                "source_snapshot_id",
                "raw_generated_on",
                "build_id",
                "relational_materialization_sha256",
                "compact_sha256",
                "lineage_sha256",
            }:
                if not isinstance(entry, str) or not entry.strip():
                    raise ValueError(
                        f"Invalid {label} Neotoma identity {key}: {invalid_value_description(entry)}"
                    )
                if key.endswith("sha256") and not re.fullmatch(r"[0-9a-f]{64}", entry):
                    raise ValueError(f"Invalid {label} Neotoma digest {key}")
    if isinstance(schemas, Mapping):
        for key in ("relational_snapshot", "relational_manifest", "compact_lineage"):
            if key in schemas:
                required_text(schemas[key], f"{label} {key}")
        surface_schemas = schemas.get("surfaces")
        if isinstance(surface_schemas, Mapping):
            for name, schema in surface_schemas.items():
                required_text(schema, f"{label} surface {name}")
        upstream = schemas.get("upstream_archive_contract")
        if isinstance(upstream, Mapping):
            for key in ("source", "endpoint_template", "datasettype"):
                if key in upstream:
                    required_text(upstream[key], f"{label} archive {key}")
    if isinstance(artifacts, Mapping):
        for group in (
            "raw_archive",
            "relational_detail",
            "compact_site_layer",
            "compact_lineage",
        ):
            item = artifacts.get(group)
            if not isinstance(item, Mapping):
                continue
            if "path" in item:
                try:
                    safe_public_path(
                        required_text(item["path"], f"{label} {group} path")
                    )
                except ValueError as error:
                    raise ValueError(
                        f"Invalid {label} Neotoma {group} path: {invalid_value_description(item['path'])}"
                    ) from error
            for key in ("manifest_sha256", "materialization_sha256", "sha256"):
                if key in item and (
                    not isinstance(item[key], str)
                    or not re.fullmatch(r"[0-9a-f]{64}", item[key])
                ):
                    raise ValueError(
                        f"Invalid {label} Neotoma {group} digest: {invalid_value_description(item[key])}"
                    )
            parts = item.get("part_sha256")
            if isinstance(parts, Mapping):
                for name, digest in parts.items():
                    if (
                        not isinstance(name, str)
                        or safe_filename(name) != name
                        or not isinstance(digest, str)
                        or not re.fullmatch(r"[0-9a-f]{64}", digest)
                    ):
                        raise ValueError(f"Invalid {label} Neotoma raw part identity")


def optional_baseline_id(value: Mapping[str, object] | None) -> str | None:
    if value is None:
        return None
    baseline_id = value.get("baseline_id")
    return baseline_id if isinstance(baseline_id, str) else None
