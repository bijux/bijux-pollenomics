from __future__ import annotations

from collections.abc import Mapping
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import stat

from . import receipts, sead
from .constants import (
    _SEAD_NORMALIZED_ROOT,
    _SEAD_RUN_ID,
    SEAD_NORMALIZED_EVIDENCE_MANIFEST,
)
from .primitives import _non_negative_int, _positive_int


def _resolve_path(output_root: Path, repository_path: str) -> Path:
    if repository_path.startswith("data/"):
        return output_root / repository_path.removeprefix("data/")
    return output_root.parent / repository_path


def _path_has_content(path: Path, repository_path: str) -> bool:
    """Accept only structurally governed evidence at the exact declared path."""
    if repository_path.startswith("data/hyde/3.5/"):
        # No native release verifier is shipped yet. Do not let the generic
        # versioned-JSON shape check promote fixtures to materialized evidence.
        return False
    try:
        file_stat = path.lstat()
    except OSError:
        return False
    if (
        not stat.S_ISREG(file_stat.st_mode)
        or path.is_symlink()
        or file_stat.st_size <= 0
        or path.name.startswith(".")
    ):
        return False
    if (
        path.name == "admission.json"
        and path.parent.name == _SEAD_RUN_ID
        and path.parent.parent.name == "acquisitions"
    ):
        return sead._valid_sead_admission(path)
    if path.suffix in {".json", ".geojson"}:
        return _valid_json_evidence(path, repository_path)
    if path.suffix == ".csv" or path.suffix == ".anno":
        return _valid_delimited_evidence(path)
    return False


def _read_evidence_json(path: Path) -> object:
    """Decode unambiguous finite JSON for both evidence and its owning manifest."""

    def unique_members(items: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON evidence member")
            result[key] = value
        return result

    def finite_float(text: str) -> float:
        value = float(text)
        if not math.isfinite(value):
            raise ValueError("nonfinite JSON evidence number")
        return value

    def invalid_constant(_text: str) -> None:
        raise ValueError("nonfinite JSON evidence constant")

    return json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=unique_members,
        parse_float=finite_float,
        parse_constant=invalid_constant,
    )


def _valid_json_evidence(path: Path, repository_path: str) -> bool:
    try:
        payload = _read_evidence_json(path)
    except (OSError, UnicodeError, ValueError, RecursionError):
        return False
    if not isinstance(payload, dict):
        return False
    if repository_path.endswith(".geojson"):
        return _valid_geojson(payload)
    if "/neotoma/relational/surfaces/" in repository_path:
        return _valid_neotoma_part(path, payload)
    if repository_path == "data/neotoma/relational/manifest.json":
        return _valid_neotoma_manifest(path, payload)
    if repository_path == SEAD_NORMALIZED_EVIDENCE_MANIFEST:
        return sead._valid_sead_evidence_manifest(path, payload)
    if repository_path.startswith(f"{_SEAD_NORMALIZED_ROOT}/"):
        return sead._valid_sead_evidence_member(path, payload, repository_path)
    if "/sead/raw/acquisitions/" in repository_path and "/payloads/" in repository_path:
        return sead._valid_sead_table_payload(path, payload)
    if repository_path == "data/landclim/raw/landclim_sources.json":
        return receipts._valid_landclim_receipt(path, payload)
    if repository_path == "data/boundaries/raw/source_manifest.json":
        return receipts._valid_boundary_receipt(path, payload)
    if repository_path == "data/aadr/v66/release_manifest.json":
        return receipts._valid_aadr_receipt(path, payload)
    if repository_path == "data/svar/raw/svar_lake_registry_manifest.json":
        matched = _positive_int(payload.get("matched_lake_count"))
        normalized = _positive_int(payload.get("normalized_lake_count"))
        return (
            payload.get("source") == "SMHI SVAR"
            and matched is not None
            and normalized is not None
            and matched == normalized
            and isinstance(payload.get("source_url"), str)
            and bool(payload["source_url"].strip())
            and isinstance(payload.get("wfs_url"), str)
            and bool(payload["wfs_url"].strip())
        )
    if repository_path == "data/raa/normalized/sweden_archaeology_layer.json":
        counts = payload.get("counts")
        return (
            payload.get("source") == "Riksantikvarieämbetet"
            and isinstance(counts, dict)
            and bool(counts)
            and all(_non_negative_int(value) is not None for value in counts.values())
            and _positive_int(payload.get("density_feature_count")) is not None
        )
    if repository_path == "data/raa/raw/fornsok_domains.json":
        return len(payload) >= 5 and all(
            isinstance(value, list) and value for value in payload.values()
        )
    return _valid_versioned_json(payload)


def _valid_geojson(payload: Mapping[str, object]) -> bool:
    features = payload.get("features")
    if payload.get("type") != "FeatureCollection" or not isinstance(features, list):
        return False
    if not features:
        return False
    return all(
        isinstance(feature, dict)
        and feature.get("type") == "Feature"
        and isinstance(feature.get("geometry"), dict)
        and isinstance(feature.get("properties"), dict)
        and bool(feature["properties"])
        for feature in features
    )


def _valid_versioned_json(payload: Mapping[str, object]) -> bool:
    schema_version = payload.get("schema_version")
    if not isinstance(schema_version, str) or not schema_version.strip():
        return False
    collections = [
        value
        for key, value in payload.items()
        if key != "schema_version" and isinstance(value, (list, dict)) and value
    ]
    if not collections:
        return False
    for count_key, collection_key in (
        ("row_count", "rows"),
        ("cell_count", "cells"),
        ("asset_count", "assets"),
        ("country_count", "countries"),
    ):
        if count_key in payload and collection_key in payload:
            collection = payload[collection_key]
            count = payload[count_key]
            if (
                not isinstance(collection, list)
                or type(count) is not int
                or count < 0
                or count != len(collection)
            ):
                return False
    return True


def _valid_delimited_evidence(path: Path) -> bool:
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    delimiter = "\t" if path.suffix == ".anno" else ","
    rows = [row for row in csv.reader(io.StringIO(content), delimiter=delimiter) if row]
    if len(rows) < 2:
        return False
    column_count = len(rows[0])
    return column_count > 1 and all(len(row) == column_count for row in rows[1:])


def _valid_neotoma_part(path: Path, payload: Mapping[str, object]) -> bool:
    rows = payload.get("rows")
    surface = path.parent.name
    if (
        payload.get("schema_version") != "neotoma-relational-part.v1"
        or payload.get("source_family") != "neotoma"
        or payload.get("surface") != surface
        or not isinstance(rows, list)
        or not rows
        or _positive_int(payload.get("row_count")) != len(rows)
    ):
        return False
    manifest_path = path.parents[2] / "manifest.json"
    try:
        manifest = _read_evidence_json(manifest_path)
        if not isinstance(manifest, dict):
            return False
        surface_record = manifest["surfaces"][surface]
        relative_path = path.relative_to(path.parents[2]).as_posix()
        parts = surface_record["parts"]
        if not isinstance(parts, list) or not all(
            isinstance(record, dict) for record in parts
        ):
            return False
        matches = [record for record in parts if record.get("path") == relative_path]
        if len(matches) != 1:
            return False
        part_record = matches[0]
    except (
        OSError,
        UnicodeDecodeError,
        ValueError,
        RecursionError,
        KeyError,
        TypeError,
    ):
        return False
    return bool(
        _positive_int(part_record.get("row_count")) == len(rows)
        and part_record.get("sha256") == hashlib.sha256(path.read_bytes()).hexdigest()
    )


def _valid_neotoma_manifest(path: Path, payload: Mapping[str, object]) -> bool:
    surfaces = payload.get("surfaces")
    reconciliation = payload.get("reconciliation")
    if (
        payload.get("schema_version")
        != "neotoma-relational-materialization-manifest.v1"
        or payload.get("source_family") != "neotoma"
        or not isinstance(surfaces, dict)
        or not surfaces
        or not isinstance(reconciliation, dict)
    ):
        return False
    reconciliation_path = path.parent / str(reconciliation.get("path", ""))
    try:
        return (
            reconciliation_path.is_file()
            and reconciliation.get("sha256")
            == hashlib.sha256(reconciliation_path.read_bytes()).hexdigest()
            and all(
                isinstance(record, dict)
                and _positive_int(record.get("row_count")) is not None
                and isinstance(record.get("parts"), list)
                and len(record["parts"]) == _positive_int(record.get("part_count"))
                for record in surfaces.values()
            )
        )
    except OSError:
        return False
