"""Capture source-qualified LandClim II rows for retained atlas consumers."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import tempfile
from typing import Any

from bijux_pollenomics.collection.sources.boundaries.collection import (
    BOUNDARY_CODES,
    NATURAL_EARTH_ADMIN0_URL,
    NATURAL_EARTH_TERMS_URL,
    NATURAL_EARTH_VERSION,
)
from bijux_pollenomics.collection.sources.boundaries.store import (
    load_country_boundaries,
)
from bijux_pollenomics.collection.sources.landclim.publication_rows import (
    RECEIPT_SHA256,
)
from bijux_pollenomics.collection.sources.landclim.quality import (
    landclim_ii_quality_lookup,
)
from bijux_pollenomics.config import NORDIC_BBOX
from bijux_pollenomics.core.filesystem import read_regular_file

from ..landclim_ii import _merge_landclim_ii_time_windows

_MAX_ARCHIVE = 16 * 1024 * 1024
_MAX_QUALITY = 4 * 1024 * 1024
SCIENCE_FIELDS = (
    "reconstruction_values",
    "standard_errors",
    "quality_class",
    "time_start_bp",
    "time_end_bp",
    "country",
)


@dataclass(frozen=True)
class LandClimAtlasSourceCapture:
    """Source-replayed science fields and selected zero-mass record identities.

    Digests bind supplied local bytes; they do not attest source rights or scientific validity.
    """

    records: dict[str, dict[str, Any]]
    sources: tuple[tuple[Path, str, int], ...]

    @property
    def receipt_sha256(self) -> str:
        """Return the independently pinned LandClim source receipt identity."""
        return RECEIPT_SHA256

    def verify_sources(self) -> None:
        for path, digest, limit in self.sources:
            if (
                hashlib.sha256(read_regular_file(path, max_bytes=limit)).hexdigest()
                != digest
            ):
                raise ValueError(
                    "LandClim modeled source changed during candidate build"
                )


def capture_landclim_atlas_source(
    data_root: Path,
    *,
    archive_sha256: str,
    quality_sha256: str,
    boundary_sources: tuple[tuple[Path, str, int], ...],
    scratch_root: Path,
) -> LandClimAtlasSourceCapture:
    """Reconstruct the source-selected Nordic rows from bounded, pinned inputs."""
    root = Path(data_root).absolute()
    raw = root / "landclim/raw"
    inputs = (
        (raw / "landclim_ii_reveals_results.zip", archive_sha256, _MAX_ARCHIVE),
        (raw / "landclim_ii_grid_cell_quality.xlsx", quality_sha256, _MAX_QUALITY),
    )
    receipt_path = raw / "landclim_sources.json"
    receipt = read_regular_file(receipt_path, max_bytes=1024 * 1024)
    if hashlib.sha256(receipt).hexdigest() != RECEIPT_SHA256:
        raise ValueError("LandClim source receipt differs from the qualified edition")
    declaration = json.loads(receipt)
    assets = declaration.get("assets") if isinstance(declaration, dict) else None
    if not isinstance(assets, list):
        raise ValueError("LandClim source receipt assets differ")
    for path, expected, _ in inputs:
        entries = [
            row
            for row in assets
            if isinstance(row, dict) and row.get("filename") == path.name
        ]
        if (
            len(entries) != 1
            or entries[0].get("dataset_id") != "937075"
            or entries[0].get("dataset_doi") != "https://doi.org/10.1594/PANGAEA.937075"
            or entries[0].get("sha256") != expected
        ):
            raise ValueError(
                "LandClim input is not bound to the qualified source receipt"
            )
    bodies = []
    for path, expected, limit in inputs:
        body = read_regular_file(path, max_bytes=limit)
        if hashlib.sha256(body).hexdigest() != expected:
            raise ValueError(
                "LandClim modeled source differs from its declared identity"
            )
        bodies.append(body)
    boundary_root = root / "boundaries"
    boundary_paths = {
        path: (digest, limit)
        for path, digest, limit in boundary_sources
        if path.is_relative_to(boundary_root)
    }
    expected_boundary_paths = {boundary_root / "raw" / "source_manifest.json"} | {
        boundary_root / "raw" / f"{country.casefold()}.geojson"
        for country in BOUNDARY_CODES
    }
    if set(boundary_paths) != expected_boundary_paths or len(boundary_sources) != len(
        boundary_paths
    ):
        raise ValueError("LandClim boundary source inventory differs")
    boundary_buffers = {}
    for path, (digest, limit) in boundary_paths.items():
        body = read_regular_file(path, max_bytes=limit)
        if hashlib.sha256(body).hexdigest() != digest:
            raise ValueError("LandClim boundary source changed")
        boundary_buffers[path] = body
    boundaries = load_country_boundaries(
        output_root=boundary_root,
        boundary_codes=BOUNDARY_CODES,
        natural_earth_version=NATURAL_EARTH_VERSION,
        natural_earth_admin0_url=NATURAL_EARTH_ADMIN0_URL,
        natural_earth_terms_url=NATURAL_EARTH_TERMS_URL,
        byte_reader=lambda path: boundary_buffers[path.absolute()],
    )
    if boundaries is None:
        raise ValueError("LandClim boundary authority is incomplete")
    features: dict[tuple[str, str, str], dict[str, object]] = {}
    with tempfile.TemporaryDirectory(
        prefix="landclim-refusal-", dir=scratch_root
    ) as directory:
        archive, quality = (Path(directory) / path.name for path, _, _ in inputs)
        archive.write_bytes(bodies[0])
        quality.write_bytes(bodies[1])
        _merge_landclim_ii_time_windows(
            features,
            archive,
            quality_by_grid=landclim_ii_quality_lookup(quality),
            bbox=NORDIC_BBOX,
            country_boundaries=boundaries,
        )
    records: dict[str, dict[str, Any]] = {}
    for feature in features.values():
        props = feature["properties"]
        if not isinstance(props, dict) or not isinstance(props.get("record_id"), str):
            raise ValueError("LandClim modeled source record differs")
        identity = props["record_id"]
        if identity in records:
            raise ValueError("LandClim modeled source identity is duplicated")
        records[identity] = {key: props[key] for key in SCIENCE_FIELDS}
        records[identity]["geometry"] = feature["geometry"]
    result = LandClimAtlasSourceCapture(
        records,
        inputs + ((receipt_path, RECEIPT_SHA256, 1024 * 1024),) + boundary_sources,
    )
    result.verify_sources()
    return result
