"""Replay compact Neotoma site displays from pinned local source buffers."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from bijux_pollenomics.collection.exports.context_points import context_points_geojson
from bijux_pollenomics.collection.sources.boundaries.collection import (
    BOUNDARY_CODES,
    NATURAL_EARTH_ADMIN0_URL,
    NATURAL_EARTH_TERMS_URL,
    NATURAL_EARTH_VERSION,
)
from bijux_pollenomics.collection.sources.boundaries.store import (
    load_country_boundaries,
)
from bijux_pollenomics.collection.sources.neotoma.client import _unique_json_members
from bijux_pollenomics.collection.sources.neotoma.flat_count_precision import (
    check_flat_count_tokens,
)
from bijux_pollenomics.collection.sources.neotoma.flat_site_precision import (
    check_flat_site_tokens,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from .projection import normalize_neotoma_rows

_RAW_LIMIT = 16 * 1024 * 1024
_MANIFEST_LIMIT = 64 * 1024
_BOUNDARY_LIMIT = 4 * 1024 * 1024


@dataclass(frozen=True)
class NeotomaSiteSourceCapture:
    """A compact replay and the bounded source identities it consumed."""

    compact_bytes: bytes
    sources: tuple[tuple[Path, str, int], ...]

    def verify_sources(self) -> None:
        """Recheck captured sources; this does not attest an atomic snapshot."""
        for path, digest, limit in self.sources:
            if (
                hashlib.sha256(read_regular_file(path, max_bytes=limit)).hexdigest()
                != digest
            ):
                raise ValueError("Neotoma site source changed during candidate build")


def capture_neotoma_site_source(
    data_root: Path, *, raw_sha256: str, boundary_manifest_sha256: str
) -> NeotomaSiteSourceCapture:
    """Replay the compact owner from held bytes and caller-declared identities.

    This checks local materialization consistency, not acquisition provenance,
    permissions or scientific admission. Source rechecks are sequential.
    """
    root = Path(data_root).absolute()
    raw_path = root / "neotoma/raw/neotoma_pollen_sites.json"
    boundary_root = root / "boundaries"
    boundary_raw = boundary_root / "raw"
    manifest_path = boundary_raw / "source_manifest.json"
    raw = read_regular_file(raw_path, max_bytes=_RAW_LIMIT)
    manifest = read_regular_file(manifest_path, max_bytes=_MANIFEST_LIMIT)
    if hashlib.sha256(raw).hexdigest() != raw_sha256:
        raise ValueError("Neotoma raw inventory differs from its declared identity")
    if hashlib.sha256(manifest).hexdigest() != boundary_manifest_sha256:
        raise ValueError("Boundary receipt differs from its declared identity")
    buffers = {manifest_path: manifest}
    sources = [
        (raw_path, raw_sha256, _RAW_LIMIT),
        (manifest_path, boundary_manifest_sha256, _MANIFEST_LIMIT),
    ]
    for country in BOUNDARY_CODES:
        path = boundary_raw / f"{country.casefold()}.geojson"
        body = read_regular_file(path, max_bytes=_BOUNDARY_LIMIT)
        buffers[path] = body
        sources.append((path, hashlib.sha256(body).hexdigest(), _BOUNDARY_LIMIT))
    boundaries = load_country_boundaries(
        output_root=boundary_root,
        boundary_codes=BOUNDARY_CODES,
        natural_earth_version=NATURAL_EARTH_VERSION,
        natural_earth_admin0_url=NATURAL_EARTH_ADMIN0_URL,
        natural_earth_terms_url=NATURAL_EARTH_TERMS_URL,
        byte_reader=lambda path: buffers[path.absolute()],
    )
    if boundaries is None:
        raise ValueError("Boundary source authority is incomplete")
    content = raw.decode("utf-8")
    payload = json.loads(content, object_pairs_hook=_unique_json_members)
    if not isinstance(payload, dict):
        raise ValueError("Neotoma raw inventory must be an object")
    check_flat_site_tokens(content, payload)
    check_flat_count_tokens(content, payload)
    rows = payload.get("rows")
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("Neotoma raw inventory must contain only object rows")
    records = normalize_neotoma_rows(
        rows,
        (4.0, 54.0, 35.0, 72.0),
        {country: boundaries[country] for country in sorted(boundaries)},
    )
    compact = json.dumps(
        context_points_geojson(records), indent=2, ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    capture = NeotomaSiteSourceCapture(compact, tuple(sources))
    capture.verify_sources()
    return capture
