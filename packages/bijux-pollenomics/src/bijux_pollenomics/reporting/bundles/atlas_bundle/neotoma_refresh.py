"""Build a source-bound candidate for retained Nordic Neotoma site displays."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
import hashlib
import json
from pathlib import Path

from bijux_pollenomics.collection.sources.neotoma.context_points.source_capture import (
    capture_neotoma_site_source,
)
from bijux_pollenomics.core.filesystem import BoundedInputTree, read_regular_file
from bijux_pollenomics.core.geospatial.geojson import JsonObject
from bijux_pollenomics.core.owned_tree import (
    build_staging_output_dir,
    publish_new_output_tree,
)
from bijux_pollenomics.reporting.map_document.neotoma_site_context import (
    reconcile_neotoma_site_popups,
)
from bijux_pollenomics.reporting.map_document.render import write_static_map_document
from bijux_pollenomics.reporting.map_document.static_assets import (
    write_static_atlas_assets,
)
from bijux_pollenomics.reporting.map_document.static_assets.retained import (
    read_retained_atlas,
)
from bijux_pollenomics.reporting.modeled_context.publication_projection import (
    project_modeled_context_layers,
)
from bijux_pollenomics.reporting.rendering.artifacts import (
    copy_map_assets,
    resolve_map_asset_source_dir,
)
from bijux_pollenomics.reporting.scope_policy import MAP_SCOPE_POLICIES

_COMPACT_MAX_BYTES = 4 * 1024 * 1024
_UI_ASSET_MAX_BYTES = 128 * 1024 * 1024
_UI_ASSET_MAX_FILES = 512


def _withheld_zero_mass_ids(layers: list[JsonObject]) -> set[str]:
    """Identify the writer's explicit zero-mass refusals without changing inputs."""
    result: set[str] = set()
    for layer in project_modeled_context_layers(layers):
        geojson = layer.get("geojson")
        if not isinstance(geojson, Mapping):
            continue
        features = geojson.get("features")
        if not isinstance(features, list):
            raise ValueError("Projected polygon features are invalid")
        for feature in features:
            properties = (
                feature.get("properties") if isinstance(feature, Mapping) else None
            )
            if (
                not isinstance(properties, Mapping)
                or properties.get("publication_value_posture")
                != "invalid_zero_mass_replaced_with_null"
            ):
                continue
            identity = properties.get("record_id")
            if not isinstance(identity, str) or not identity or identity in result:
                raise ValueError("Zero-mass modeled identity is missing or duplicated")
            result.add(identity)
    return result


def _copy_bound_map_assets(staging: Path) -> None:
    """Verify copied UI bytes against a bounded, rechecked source inventory."""
    source = resolve_map_asset_source_dir().absolute()
    with BoundedInputTree(
        source, max_bytes=_UI_ASSET_MAX_BYTES, max_files=_UI_ASSET_MAX_FILES
    ) as tree:
        expected = {
            name: hashlib.sha256(tree.read(source / name)).hexdigest()
            for name in tree.files
        }
        destination = copy_map_assets(staging)
        with BoundedInputTree(
            destination, max_bytes=_UI_ASSET_MAX_BYTES, max_files=_UI_ASSET_MAX_FILES
        ) as copied:
            if copied.files.keys() != expected.keys():
                raise ValueError("Copied map asset inventory differs")
            for name, digest in expected.items():
                if (
                    hashlib.sha256(copied.read(destination / name)).hexdigest()
                    != digest
                ):
                    raise ValueError("Copied map asset bytes differ")
            copied.validate()
        tree.validate()


def build_neotoma_site_atlas_candidate(
    *,
    repository_root: Path,
    retained_manifest: Path,
    retained_manifest_sha256: str,
    compact_path: Path,
    compact_sha256: str,
    source_data_root: Path,
    raw_site_sha256: str,
    boundary_manifest_sha256: str,
    boundary_digest_transition: tuple[str, str] | None = None,
    expected_zero_mass_ids: frozenset[str],
    output_root: Path,
    generated_on: str,
) -> Path:
    """Build a new artifact tree; input hashes do not establish source rights.

    The caller owns the retained identity, the compact materialization and the
    review of cross-domain publication changes. Source rechecks are sequential,
    not an atomic snapshot or an attestation of the executing code.
    """
    root = Path(repository_root).absolute()
    destination = Path(output_root).absolute()
    try:
        if date.fromisoformat(generated_on).isoformat() != generated_on:
            raise ValueError
    except (TypeError, ValueError) as error:
        raise ValueError("Candidate requires an ISO calendar date") from error
    if (
        root.resolve(strict=True) != root
        or destination.parent.resolve(strict=True) != destination.parent
    ):
        raise ValueError("Candidate requires physical repository and output paths")
    if (
        not destination.is_relative_to(root / "artifacts")
        or destination == root / "artifacts"
    ):
        raise ValueError("Candidate output must be within repository artifacts")
    staging = build_staging_output_dir(destination)
    if (
        destination.exists()
        or destination.is_symlink()
        or staging.exists()
        or staging.is_symlink()
    ):
        raise FileExistsError("Candidate destination or staging tree already exists")
    compact_path = Path(compact_path).absolute()
    compact = read_regular_file(compact_path, max_bytes=_COMPACT_MAX_BYTES)
    if hashlib.sha256(compact).hexdigest() != compact_sha256:
        raise ValueError("Compact Neotoma layer differs from its declared identity")
    decoded = json.loads(compact)
    if not isinstance(decoded, dict):
        raise ValueError("Compact Neotoma layer is not an object")
    source = capture_neotoma_site_source(
        source_data_root,
        raw_sha256=raw_site_sha256,
        boundary_manifest_sha256=boundary_manifest_sha256,
    )
    if source.compact_bytes != compact:
        raise ValueError("Compact Neotoma layer differs from its source replay")
    atlas = read_retained_atlas(
        retained_manifest, manifest_sha256=retained_manifest_sha256
    )
    if atlas.scope_slug != "nordic":
        raise ValueError("Retained atlas is not the Nordic scope")
    points = reconcile_neotoma_site_popups(
        atlas.point_layers,
        decoded,
        source_path=compact_path,
        boundary_digest_transition=boundary_digest_transition,
    )
    if _withheld_zero_mass_ids(atlas.polygon_layers) != expected_zero_mass_ids:
        raise ValueError("Zero-mass modeled refusal inventory differs")
    staging.mkdir()
    assets = write_static_atlas_assets(
        staging,
        slug="nordic",
        version=atlas.version,
        point_layers=points,
        polygon_layers=atlas.polygon_layers,
        detail_records=atlas.details,
        scientific_signals=atlas.signals,
        edge_records=atlas.edges,
        sequence_records=atlas.sequences,
    )
    _copy_bound_map_assets(staging)
    write_static_map_document(
        output_path=staging / "nordic_map.html",
        title="Nordic Evidence Surface",
        version=atlas.version,
        generated_on=generated_on,
        countries=("Sweden", "Norway", "Finland", "Denmark"),
        policy=MAP_SCOPE_POLICIES["nordic"],
        point_layers=points,
        polygon_layers=atlas.polygon_layers,
        asset_base_path="_map_assets",
        static_assets=assets,
    )
    atlas.verify_sources()
    source.verify_sources()
    if read_regular_file(compact_path, max_bytes=_COMPACT_MAX_BYTES) != compact:
        raise ValueError("Compact Neotoma layer changed during candidate build")
    receipt = {
        "schema_version": "neotoma-site-atlas-candidate.v1",
        "retained_manifest_sha256": retained_manifest_sha256,
        "retained_atlas_build_id": atlas.build_id,
        "compact_sha256": compact_sha256,
        "raw_site_sha256": raw_site_sha256,
        "boundary_manifest_sha256": boundary_manifest_sha256,
        "boundary_digest_transition": boundary_digest_transition,
        "atlas_build_id": assets.manifest["build_id"],
        "zero_mass_refused_record_ids": sorted(expected_zero_mass_ids),
        "source_rights_or_scientific_admission_asserted": False,
        "atomic_input_snapshot_attested": False,
        "compact_source_replayed_from_pinned_buffers": True,
        "executing_code_attested": False,
    }
    (staging / "candidate-receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    publish_new_output_tree(final_output_root=destination, staging_output_root=staging)
    return destination
