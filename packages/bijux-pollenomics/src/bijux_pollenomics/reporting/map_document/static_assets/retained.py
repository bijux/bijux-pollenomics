"""Read a pinned historical atlas without reinterpreting its old selectors."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import cast

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.core.geospatial.geojson import JsonObject

from .asset_inventory import normalize_asset_inventory
from .budgets import (
    ATLAS_BOOTSTRAP_MAX_BYTES,
    ATLAS_CHUNK_MAX_BYTES,
    ATLAS_STATIC_ASSETS_MAX_BYTES,
    ATLAS_STATIC_ASSETS_MAX_FILES,
)
from .serialization import decode_chunk_script


@dataclass(frozen=True)
class RetainedAtlas:
    """Decoded historical domains; source rights and scientific admission are separate."""

    point_layers: list[JsonObject]
    polygon_layers: list[JsonObject]
    details: list[JsonObject]
    signals: list[JsonObject]
    edges: list[JsonObject]
    sequences: list[JsonObject]
    scope_slug: str
    version: str
    build_id: str
    manifest_path: Path
    manifest_sha256: str
    source_chunks: tuple[tuple[Path, str, int], ...]

    def verify_sources(self) -> None:
        """Recheck the captured sources; this is not an atomic snapshot."""
        manifest = read_regular_file(
            self.manifest_path, max_bytes=ATLAS_BOOTSTRAP_MAX_BYTES
        )
        if hashlib.sha256(manifest).hexdigest() != self.manifest_sha256:
            raise ValueError("Retained atlas manifest changed during capture")
        for path, expected_sha, expected_size in self.source_chunks:
            data = read_regular_file(path, max_bytes=ATLAS_CHUNK_MAX_BYTES)
            if (
                len(data) != expected_size
                or hashlib.sha256(data).hexdigest() != expected_sha
            ):
                raise ValueError("Retained atlas script changed during capture")


def read_retained_atlas(manifest_path: Path, *, manifest_sha256: str) -> RetainedAtlas:
    """Bind every input to a caller-pinned manifest and reconstruct its domains.

    Old temporal-selection metadata is retained as historical evidence, not
    revalidated against a newer selector. Sequential reads and rechecks do not
    constitute an atomic filesystem snapshot.
    """
    if (
        not isinstance(manifest_sha256, str)
        or len(manifest_sha256) != 64
        or any(c not in "0123456789abcdef" for c in manifest_sha256)
    ):
        raise ValueError("Retained atlas requires an exact manifest SHA-256")
    manifest_path = Path(manifest_path).absolute()
    root = manifest_path.parent
    manifest_bytes = read_regular_file(
        manifest_path, max_bytes=ATLAS_BOOTSTRAP_MAX_BYTES
    )
    if hashlib.sha256(manifest_bytes).hexdigest() != manifest_sha256:
        raise ValueError("Retained atlas manifest differs from its declared identity")
    manifest = json.loads(manifest_bytes)
    if (
        not isinstance(manifest, dict)
        or manifest.get("schema_version") != "atlas-static-bootstrap.v2"
    ):
        raise ValueError("Retained atlas requires the supported historical bootstrap")
    scope_slug, version, build_id = (
        manifest.get("scope_slug"),
        manifest.get("version"),
        manifest.get("build_id"),
    )
    if (
        not isinstance(scope_slug, str)
        or not scope_slug
        or not isinstance(version, str)
        or not version
        or not isinstance(build_id, str)
        or not build_id.startswith("atlas-")
        or len(build_id) != 70
        or any(c not in "0123456789abcdef" for c in build_id[6:])
    ):
        raise ValueError("Retained atlas build identity is invalid")
    rows = normalize_asset_inventory(manifest.get("assets"))
    if (
        len(rows) > ATLAS_STATIC_ASSETS_MAX_FILES
        or sum(cast(int, r["byte_count"]) for r in rows) > ATLAS_STATIC_ASSETS_MAX_BYTES
    ):
        raise ValueError("Retained atlas exceeds its asset budget")
    payloads: dict[str, dict[str, object]] = {}
    captured: list[tuple[Path, str, int]] = []
    for row in rows:
        name = cast(str, row["path"])
        if name in {".", ".."} or any(c in name for c in ("/", "\\", ":", "\x00")):
            raise ValueError("Retained atlas asset path is not a basename")
        path = root / name
        expected_size = cast(int, row["byte_count"])
        expected_sha = cast(str, row["sha256"])
        data = read_regular_file(path, max_bytes=ATLAS_CHUNK_MAX_BYTES)
        if (
            len(data) != expected_size
            or hashlib.sha256(data).hexdigest() != expected_sha
        ):
            raise ValueError("Retained atlas script differs from its manifest")
        key = cast(str, row["asset_key"])
        if key in payloads:
            raise ValueError("Retained atlas has a duplicate asset identity")
        payload = decode_chunk_script(
            data,
            expected_asset_key=key,
            expected_payload_sha256=cast(str, row["payload_sha256"]),
            expected_payload_encoding=cast(str, row["payload_encoding"]),
            expected_decoded_byte_count=cast(int | None, row.get("decoded_byte_count")),
        )
        if any(
            payload.get(field) != manifest.get(field)
            for field in ("build_id", "scope_slug", "version")
        ):
            raise ValueError("Retained atlas payload belongs to another build")
        compatibility = manifest.get("compatibility")
        if not isinstance(compatibility, dict):
            raise ValueError("Retained atlas compatibility is invalid")
        schema_field = {
            "nodes": "node_schema",
            "details": "detail_schema",
            "provenance": "provenance_schema",
            "edges": "edge_schema",
            "sequences": "sequence_schema",
        }.get(cast(str, row["domain"]))
        if schema_field is not None and payload.get(
            "schema_version"
        ) != compatibility.get(schema_field):
            raise ValueError("Retained atlas payload schema differs from its manifest")
        payloads[key] = payload
        captured.append((path, expected_sha, expected_size))
    provenance = [
        payloads[cast(str, r["asset_key"])] for r in rows if r["domain"] == "provenance"
    ]
    if len(provenance) != 1 or any(r["domain"] == "resources" for r in rows):
        raise ValueError("Retained atlas domain layout is unsupported")
    metadata = provenance[0].get("layers")
    if not isinstance(metadata, list):
        raise ValueError("Retained atlas layer metadata is missing")
    node_payloads = [
        (r, payloads[cast(str, r["asset_key"])]) for r in rows if r["domain"] == "nodes"
    ]
    points: list[JsonObject] = []
    polygons: list[JsonObject] = []
    seen_layers: set[int] = set()
    for entry in metadata:
        if (
            not isinstance(entry, dict)
            or type(entry.get("layer_index")) is not int
            or not isinstance(entry.get("layer"), dict)
        ):
            raise ValueError("Retained atlas layer identity is invalid")
        index = entry["layer_index"]
        if index in seen_layers:
            raise ValueError("Retained atlas layer identity is duplicated")
        seen_layers.add(index)
        features: dict[int, JsonObject] = {}
        for node_row, payload in node_payloads:
            if payload.get("layer_index") != index:
                continue
            if (
                payload.get("layer_key") != entry["layer"].get("key")
                or payload.get("layer_kind") != entry.get("layer_kind")
                or node_row.get("layer_index") != index
                or node_row.get("layer_key") != payload.get("layer_key")
            ):
                raise ValueError("Retained atlas node ownership differs")
            positions, values = payload.get("feature_indexes"), payload.get("features")
            if (
                not isinstance(positions, list)
                or not isinstance(values, list)
                or len(positions) != len(values)
                or len(values) != node_row.get("record_count")
            ):
                raise ValueError("Retained atlas node membership is invalid")
            for position, value in zip(positions, values, strict=True):
                if (
                    type(position) is not int
                    or position < 0
                    or position in features
                    or not isinstance(value, dict)
                ):
                    raise ValueError("Retained atlas node identity is invalid")
                features[position] = value
        if sorted(features) != list(range(len(features))) or entry.get(
            "feature_count"
        ) != len(features):
            raise ValueError("Retained atlas layer population is incomplete")
        layer = dict(entry["layer"])
        ordered = [features[i] for i in range(len(features))]
        if entry.get("layer_kind") == "point":
            layer["features"] = ordered
            points.append(layer)
        elif entry.get("layer_kind") == "polygon" and isinstance(
            layer.get("geojson"), dict
        ):
            layer["geojson"] = {**layer["geojson"], "features": ordered}
            polygons.append(layer)
        else:
            raise ValueError("Retained atlas layer kind is unsupported")
    if sorted(seen_layers) != list(range(len(seen_layers))) or any(
        payload.get("layer_index") not in seen_layers for _, payload in node_payloads
    ):
        raise ValueError("Retained atlas has an unowned node layer")

    def records(domain: str) -> list[JsonObject]:
        result: list[JsonObject] = []
        for row in rows:
            if row["domain"] != domain:
                continue
            values = payloads[cast(str, row["asset_key"])].get("records")
            if (
                not isinstance(values, list)
                or not all(isinstance(v, dict) for v in values)
                or len(values) != row.get("record_count")
            ):
                raise ValueError("Retained atlas domain records are invalid")
            result.extend(values)
        return result

    signals = provenance[0].get("scientific_signals")
    if not isinstance(signals, list) or not all(isinstance(v, dict) for v in signals):
        raise ValueError("Retained atlas scientific signals are invalid")
    result = RetainedAtlas(
        points,
        polygons,
        records("details"),
        signals,
        records("edges"),
        records("sequences"),
        scope_slug,
        version,
        build_id,
        manifest_path,
        manifest_sha256,
        tuple(captured),
    )
    result.verify_sources()
    return result
