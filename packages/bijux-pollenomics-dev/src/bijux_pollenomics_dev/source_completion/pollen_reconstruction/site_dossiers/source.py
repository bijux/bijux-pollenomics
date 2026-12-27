"""Bind private dossier context to the freshly assessed source transaction."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from .records import build_dossiers


@dataclass(frozen=True)
class DossierInputs:
    """Named source identities already admitted by the observed-profile owner."""

    repository: Path
    register: Path
    register_sha256: str
    raw_root: Path
    normalized_root: Path
    lookup_path: Path
    lookup_bytes: bytes
    archive_path: Path | None
    archive_bytes: bytes | None


@dataclass(frozen=True)
class PreparedDossiers:
    """Prepared private views and source snapshots for publication-time checks."""

    dossiers: list[dict[str, Any]]
    input_hashes: dict[str, str]
    inputs: DossierInputs
    snapshots: tuple[tuple[Path, bytes, int], ...]
    source_inputs: list[dict[str, Any]]
    authority_hashes: tuple[tuple[str, str], ...]

    def assert_unchanged(self) -> None:
        """Refuse replaced source or authority bytes before publishing peers."""
        if any(
            read_regular_file(path, max_bytes=limit) != data
            for path, data, limit in self.snapshots
        ):
            raise ValueError("Dossier source changed during preparation")
        evidence = read_neotoma_evidence(
            self.inputs.raw_root, self.inputs.normalized_root
        )
        if evidence.input_records() != self.source_inputs:
            raise ValueError("Dossier source inputs changed after authority assessment")
        evidence.assert_unchanged()
        for path, expected in self.authority_hashes:
            if (
                sha256(
                    read_regular_file(Path(path), max_bytes=128 * 1024 * 1024)
                ).hexdigest()
                != expected
            ):
                raise ValueError("Dossier source authority changed after assessment")


def prepare_dossiers(
    inputs: DossierInputs,
    counts: dict[str, Any],
    product: dict[str, Any],
    historical: dict[str, Any],
    age_access: dict[str, Any],
) -> PreparedDossiers:
    """Join validated register and published context without authorizing sources."""
    root = inputs.repository
    register_bytes = read_regular_file(inputs.register, max_bytes=128 * 1024 * 1024)
    if sha256(register_bytes).hexdigest() != inputs.register_sha256:
        raise ValueError("Dossier register differs from the source transaction")
    comparison_path = (
        root
        / "docs/report/pollen-reconstruction/swedish-observed-lake-panels/report.json"
    )
    lineage_path = (
        root / "docs/report/countries/sweden/pollen-model-lineage/report.json"
    )
    atlas_path = root / "reports/science/swedish-landscape-history/atlas/sites.geojson"
    comparison_bytes = read_regular_file(comparison_path, max_bytes=128 * 1024 * 1024)
    lineage_bytes = read_regular_file(lineage_path, max_bytes=8 * 1024 * 1024)
    atlas_bytes = read_regular_file(atlas_path, max_bytes=8 * 1024 * 1024)
    profiles = json.loads(comparison_bytes)["scientific_assumptions"][
        "profiles_by_dataset_chronology_radius"
    ]
    lineage = json.loads(lineage_bytes)["sites"]
    atlas = json.loads(atlas_bytes)["features"]
    dossiers = build_dossiers(
        pq.read_table(pa.BufferReader(register_bytes)),
        product,
        historical,
        age_access,
        profiles,
        lineage,
        atlas,
    )
    snapshots = [
        (inputs.register, register_bytes, 128 * 1024 * 1024),
        (comparison_path, comparison_bytes, 128 * 1024 * 1024),
        (lineage_path, lineage_bytes, 8 * 1024 * 1024),
        (atlas_path, atlas_bytes, 8 * 1024 * 1024),
        (inputs.lookup_path, inputs.lookup_bytes, 16 * 1024 * 1024),
    ]
    if (inputs.archive_path is None) != (inputs.archive_bytes is None):
        raise ValueError(
            "Historical witness path and snapshot must be supplied together"
        )
    if inputs.archive_path is not None and inputs.archive_bytes is not None:
        snapshots.append((inputs.archive_path, inputs.archive_bytes, 256 * 1024 * 1024))
    prepared = PreparedDossiers(
        dossiers=dossiers,
        input_hashes={
            "dossier_context_sha256": sha256(comparison_bytes).hexdigest(),
            "dossier_lineage_sha256": sha256(lineage_bytes).hexdigest(),
            "dossier_atlas_sha256": sha256(atlas_bytes).hexdigest(),
        },
        inputs=inputs,
        snapshots=tuple(snapshots),
        source_inputs=deepcopy(counts["source_inputs"]),
        authority_hashes=tuple(
            sorted(counts["source_use"]["authority_input_sha256"].items())
        ),
    )
    prepared.assert_unchanged()
    return prepared
