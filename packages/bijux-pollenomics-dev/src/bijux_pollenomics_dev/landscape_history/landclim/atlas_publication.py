"""Publish a source-qualified, bounded Swedish landscape atlas."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

from .atlas_geometry import layers
from .atlas_panels import caption_bytes, caption_document, figure_bytes
from .atlas_payload import payload, script_bytes
from .atlas_sources import _read_tracked, source_frames
from .inputs import SOURCE

OWNER = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim"
WEB = f"{OWNER}/atlas_view"
SOURCE_INPUT_COMMIT = "3de0533d84a070f51cf49ad0820d824d01eaa421"
SOURCE_FRAME_SHA256 = "c7cffdb20a213a8e623038e11c5bfcec8cd4deb7df0d28895deb95f6560aad23"


def _json(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        + "\n"
    ).encode()


def _source_blob_oid(root: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), "rev-parse", f"HEAD:{SOURCE}"],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _validate_source_frame(sources: dict[str, str]) -> None:
    """Keep the identified input revision bound even in a shallow checkout."""
    encoded = json.dumps(sources, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(encoded).hexdigest() != SOURCE_FRAME_SHA256:
        raise ValueError("Atlas input frame differs from its frozen source revision")


def verify_published(destination: Path) -> None:
    """Refuse outputs whose bytes differ from their retained manifest."""
    manifest = json.loads((destination / "layer-manifest.json").read_bytes())
    for name, digest in manifest["outputs_sha256"].items():
        path = destination / name
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Atlas output differs from its manifest: {name}")


def publish(repository: Path, destination: Path) -> None:
    """Write a new atlas from tracked owners and separately qualified inputs."""
    root = repository.resolve()
    target = destination.resolve()
    if not target.is_relative_to(root) or target.exists():
        raise ValueError("Atlas destination must be a new path within the repository")
    owner = root / OWNER / "atlas_publication.py"
    if owner.is_symlink() or Path(__file__).resolve() != owner.resolve():
        raise ValueError("Publication owner differs from requested checkout")
    module_paths = {
        "bijux_pollenomics_dev.landscape_history.landclim.atlas_geometry": f"{OWNER}/atlas_geometry.py",
        "bijux_pollenomics_dev.landscape_history.landclim.atlas_panels": f"{OWNER}/atlas_panels.py",
        "bijux_pollenomics_dev.landscape_history.landclim.atlas_captions": f"{OWNER}/atlas_captions.py",
        "bijux_pollenomics_dev.landscape_history.landclim.atlas_payload": f"{OWNER}/atlas_payload.py",
        "bijux_pollenomics_dev.landscape_history.landclim.atlas_sources": f"{OWNER}/atlas_sources.py",
        "bijux_pollenomics_dev.landscape_history.landclim.inputs": f"{OWNER}/inputs.py",
        "bijux_pollenomics_dev.source_completion.neotoma.cereal_window_witness": "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/neotoma/cereal_window_witness.py",
    }
    owners = {
        str(owner.relative_to(root)): hashlib.sha256(owner.read_bytes()).hexdigest()
    }
    for module, path in module_paths.items():
        loaded = getattr(sys.modules[module], "__file__", None)
        if loaded is None or Path(loaded).resolve() != (root / path).resolve():
            raise ValueError(
                f"Imported owner differs from requested checkout: {module}"
            )
        owners[path] = hashlib.sha256(_read_tracked(root, path)).hexdigest()
    frames = source_frames(root)
    _validate_source_frame(frames["sources"])
    geometry = layers(root, frames)
    review = caption_document(frames)
    document = payload(frames, geometry)
    files: dict[str, bytes] = {
        "index.html": _read_tracked(root, f"{WEB}/index.html"),
        "atlas.js": _read_tracked(root, f"{WEB}/atlas.js"),
        "atlas.css": _read_tracked(root, f"{WEB}/atlas.css"),
        "atlas-data.js": script_bytes(document),
        "grids.geojson": _json(geometry["grids"]),
        "sites.geojson": _json(geometry["sites"]),
        "caption-data.json": caption_bytes(review),
        "review-figures.svg": figure_bytes(review),
        "review-figures-high-quality.svg": figure_bytes(review, "both_high"),
    }
    manifest: dict[str, Any] = {
        "schema": "swedish-landscape-atlas-manifest.v1",
        "source_blob_oid": _source_blob_oid(root),
        "source_input_commit": SOURCE_INPUT_COMMIT,
        "source_sha256": frames["sources"],
        "owner_sha256": owners,
        "independent_validation": "unresolved: point pollen and modeled grid may share source observations",
        "age_unit": "calibrated years BP relative to 1950; point and window supports distinct",
        "coordinates": "OGC:CRS84 longitude, latitude in decimal degrees",
        "grid_unit": "modeled percentage cover; change in percentage points",
        "support": {
            "published_grid_cells": len(document["grids"]["features"]),
            "native_windows": len(document["windows"]),
            "site_metadata_records": len(document["sites"]["features"]),
        },
        "layers": {
            "grids": {
                "status": "available",
                "source": "PANGAEA 937075",
                "geometry": "whole-degree modeled source cell",
            },
            "sites": {
                "status": "metadata_only",
                "source": "PANGAEA 937075 site metadata workbook",
                "local_reconstruction": "unavailable",
            },
            "waterbodies": {
                "status": "unavailable",
                "reason": "No qualified permitted lake geometry source was admitted.",
            },
            "local_fits": {
                "status": "unavailable",
                "reason": "No qualified site dossier or local fit was admitted.",
            },
            "kk10": {
                "status": "unavailable",
                "reason": "Native source, coastal denominator and matched window support remain unqualified.",
            },
        },
        "outputs_sha256": {
            name: hashlib.sha256(content).hexdigest() for name, content in files.items()
        },
    }
    target.mkdir(parents=True, exist_ok=False)
    try:
        for name, contents in files.items():
            (target / name).write_bytes(contents)
        (target / "layer-manifest.json").write_bytes(_json(manifest))
        verify_published(target)
        if any(
            hashlib.sha256((root / path).read_bytes()).hexdigest() != digest
            for path, digest in owners.items()
        ):
            raise ValueError("Atlas owner changed during publication")
        if source_frames(root)["sources"] != frames["sources"]:
            raise ValueError("Atlas input changed during publication")
    except Exception:
        shutil.rmtree(target)
        raise


def main() -> None:
    """Render a deterministic atlas in a new repository-owned destination."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    publish(args.repository, args.destination)


if __name__ == "__main__":
    main()
