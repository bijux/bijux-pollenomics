"""Persistence of historical publication-profile numerical bundles."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.regional_draw_source import (
    REGIONAL_PARAMETER_IDENTITY_VERSION,
)
from bijux_pollenomics_lra.models.results import MultisiteRevealsResult
from bijux_pollenomics_lra.models.validation import _reject_masked_values
from bijux_pollenomics_lra.outputs.checksums import _write_checksum_manifest
from bijux_pollenomics_lra.provenance.identity import sha256_file, sha256_object

MAX_BOOTSTRAP_INDEX_ENTRIES = 1_000_000
MAX_REGIONAL_DRAW_VALUES = 1_000_000


def _validated_result_axes(result: MultisiteRevealsResult) -> None:
    """Refuse relabelled result tables before any numerical file is written."""
    identity = result.manifest.parameters.get("regional_parameter_identity")
    if (identity is not None or result.regional_parameter_sha256 is not None) and (
        result.regional_parameter_sha256 is None
        or identity
        != {
            "version": REGIONAL_PARAMETER_IDENTITY_VERSION,
            "sha256": result.regional_parameter_sha256,
        }
    ):
        raise ValueError("Regional parameter identity differs from the computed result")
    bins, taxa = result.bin_ids, result.taxon_ids
    source_axes = {
        "site_ids": list(result.site_ids),
        "bin_ids": list(bins),
        "taxon_ids": list(taxa),
    }
    if result.manifest.parameters.get("source_axes") != source_axes:
        raise ValueError(
            "Result axes must match source axes in the scientific manifest"
        )
    if result.manifest.inputs.get("source_axes") != sha256_object(source_axes):
        raise ValueError("Result axes must match hashed source axes")
    bounds = np.asarray(result.bin_bounds_bp)
    if (
        bounds.shape != (len(bins), 2)
        or bounds.dtype.kind not in "iuf"
        or not np.isfinite(bounds).all()
        or np.any(bounds[:, 0] >= bounds[:, 1])
        or np.any(bounds[1:, 0] < bounds[:-1, 1])
        or result.manifest.parameters.get("bin_bounds_bp") != bounds.tolist()
        or result.manifest.inputs.get("bin_bounds_bp") != sha256_object(bounds)
    ):
        raise ValueError("BP bin bounds must match the scientific manifest")
    if tuple(result.cover.index) != bins or tuple(result.cover.columns) != taxa:
        raise ValueError("Regional cover axes must match the input bin and taxon IDs")
    if (
        tuple(result.standard_error.index) != bins
        or tuple(result.standard_error.columns) != taxa
    ):
        raise ValueError("Regional standard-error axes must match the input IDs")
    if tuple(result.site_count.index) != bins:
        raise ValueError("Site-count bins must match the input bin IDs")
    sites = result.site_ids
    if (
        tuple(result.availability.index) != bins
        or tuple(result.availability.columns) != sites
    ):
        raise ValueError("Availability axes must match the input bin and site IDs")
    for name in ("site_cover", "site_standard_error", "deposition"):
        tables = getattr(result, name)
        if tuple(tables) != sites:
            raise ValueError(f"{name} sites must match availability sites in order")
        if any(
            tuple(table.index) != bins or tuple(table.columns) != taxa
            for table in tables.values()
        ):
            raise ValueError(f"{name} axes must match the input bin and taxon IDs")


def _bootstrap_snapshot(result: MultisiteRevealsResult) -> dict[str, np.ndarray]:
    """Own the bounded index matrices and bind them to the recorded input identity."""
    availability = result.availability.to_numpy()
    if availability.dtype != bool:
        raise ValueError("Bootstrap availability must contain boolean support")
    eligible = {
        name: np.flatnonzero(availability[position])
        for position, name in enumerate(result.bin_ids)
        if np.count_nonzero(availability[position]) > 1
    }
    if len(result.bootstrap_indices) > len(result.bin_ids):
        raise ValueError("Bootstrap indices must match supported bins")
    entries = list(result.bootstrap_indices.items())
    if {name for name, _ in entries} != set(eligible):
        raise ValueError("Bootstrap indices must match supported bins")
    total = 0
    for name, values in entries:
        if (
            not isinstance(values, np.ndarray)
            or values.dtype.kind not in "iu"
            or values.shape != (1000, len(eligible[name]))
        ):
            raise ValueError("Bootstrap indices have invalid axes or type")
        total += values.size
    if total > MAX_BOOTSTRAP_INDEX_ENTRIES:
        raise ValueError("Bootstrap indices exceed the snapshot resource limit")
    snapshot = {}
    for name, values in entries:
        captured = (
            np.ma.array(values, copy=True) if np.ma.isMaskedArray(values) else values
        )
        _reject_masked_values(captured, "bootstrap indices")
        snapshot[name] = np.array(captured, copy=True)
    if sha256_object(snapshot) != result.manifest.inputs.get("bootstrap_indices"):
        raise ValueError("bootstrap indices differ from the scientific manifest")
    if any(
        not np.isin(values, eligible[name]).all() for name, values in snapshot.items()
    ):
        raise ValueError("Bootstrap indices reference unavailable sites")
    return snapshot


def _validated_draw_bins(
    result: MultisiteRevealsResult,
    bootstrap_indices: dict[str, np.ndarray],
) -> list[tuple[int, str, np.ndarray]]:
    """Refuse malformed draw support before writing any bundle files."""
    if len(result.regional_cover_draws) > len(result.bin_ids):
        raise ValueError("Regional cover draws contain an unknown bin")
    entries = list(result.regional_cover_draws.items())
    if {name for name, _ in entries} != set(bootstrap_indices):
        raise ValueError("Regional cover draws must match multi-site bootstrap bins")
    total = 0
    for _, values in entries:
        if (
            not isinstance(values, np.ndarray)
            or values.dtype.kind not in "iuf"
            or values.shape != (1000, len(result.cover.columns))
        ):
            raise ValueError("Regional cover draws must be 1000 closed finite rows")
        total += values.size
    if total > MAX_REGIONAL_DRAW_VALUES:
        raise ValueError(
            "Regional cover draw values exceed the snapshot resource limit"
        )
    source = dict(entries)
    bins = []
    for bin_position, bin_id in enumerate(result.cover.index):
        if bin_id not in source:
            continue
        original = source[bin_id]
        captured = (
            np.ma.array(original, copy=True)
            if np.ma.isMaskedArray(original)
            else np.array(original, copy=True)
        )
        _reject_masked_values(captured, "regional cover draws")
        values = (
            np.array(captured, copy=True) if np.ma.isMaskedArray(captured) else captured
        )
        if (
            values.shape != (1000, len(result.cover.columns))
            or not np.isfinite(values).all()
            or (values < 0).any()
            or (values > 1).any()
        ):
            raise ValueError("Regional cover draws must be 1000 closed finite rows")
        bins.append((bin_position, str(bin_id), values))
    if len(bins) != len(entries):
        raise ValueError("Regional cover draws contain an unknown bin")
    return bins


def _validate_draw_csv(path: Path, taxa: tuple[str, ...]) -> str:
    """Validate the staged decimals under the reader's binary64 interpretation."""
    before = sha256_file(path)
    with path.open(newline="", encoding="utf-8") as stream:
        rows = csv.reader(stream)
        if next(rows, None) != ["draw_index", *taxa]:
            raise ValueError("Regional cover draws have invalid CSV axes")
        count = 0
        for count, row in enumerate(rows, start=1):
            if len(row) != len(taxa) + 1 or row[0] != str(count - 1):
                raise ValueError("Regional cover draws have invalid CSV axes")
            parsed = np.fromiter((float(value) for value in row[1:]), dtype=np.float64)
            if (
                not np.isfinite(parsed).all()
                or np.any(parsed < 0)
                or np.any(parsed > 1)
                or not np.isclose(parsed.sum(), 1, rtol=0, atol=1e-12)
            ):
                raise ValueError("Regional cover draws must be 1000 closed finite rows")
        if count != 1000:
            raise ValueError("Regional cover draws have invalid CSV axes")
    if sha256_file(path) != before:
        raise ValueError("Validated regional draw file changed during validation")
    return before


def _write_multisite_files(
    result: MultisiteRevealsResult,
    destination: Path,
    draw_bins: list[tuple[int, str, np.ndarray]],
    bootstrap_indices: dict[str, np.ndarray],
) -> None:
    """Build a complete bundle only inside a fresh staging directory."""
    result.cover.to_csv(destination / "regional-cover.csv", index_label="bin_id")
    result.standard_error.to_csv(
        destination / "regional-standard-error.csv", index_label="bin_id"
    )
    result.site_count.to_csv(destination / "site-count.csv", index_label="bin_id")
    result.availability.to_csv(destination / "availability.csv", index_label="bin_id")
    site_index = []
    for position, (site_id, cover) in enumerate(result.site_cover.items()):
        relative = f"site-{position}"
        path = destination / relative
        path.mkdir(exist_ok=True)
        cover.to_csv(path / "cover.csv", index_label="bin_id")
        result.site_standard_error[site_id].to_csv(
            path / "standard-error.csv", index_label="bin_id"
        )
        result.deposition[site_id].to_csv(path / "deposition.csv", index_label="bin_id")
        site_index.append({"site_id": site_id, "path": relative})
    (destination / "site-index.json").write_text(
        json.dumps(site_index, indent=2) + "\n", encoding="utf-8"
    )
    (destination / "bootstrap-indices.json").write_text(
        json.dumps(
            {name: values.tolist() for name, values in bootstrap_indices.items()},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    draw_root = destination / "regional-cover-draws"
    draw_root.mkdir(exist_ok=True)
    draw_index = []
    validated_draws = {}
    for bin_position, bin_id, values in draw_bins:
        relative = f"bin-{bin_position}.csv"
        path = draw_root / relative
        pd.DataFrame(values, columns=result.cover.columns).to_csv(
            path, index_label="draw_index"
        )
        validated_draws[f"regional-cover-draws/{relative}"] = _validate_draw_csv(
            path, result.taxon_ids
        )
        draw_index.append(
            {
                "bin_id": bin_id,
                "path": relative,
                "draw_index_base": 0,
                "draw_count": 1000,
                "taxon_ids": list(result.cover.columns),
            }
        )
    (draw_root / "index.json").write_text(
        json.dumps(draw_index, indent=2) + "\n", encoding="utf-8"
    )
    (destination / "diagnostics.json").write_text(
        json.dumps(result.diagnostics, indent=2) + "\n", encoding="utf-8"
    )
    manifest_path = destination / "run-manifest.json"
    result.manifest.write(manifest_path)
    written_manifest = json.loads(manifest_path.read_bytes())
    expected_identity = (
        None
        if result.regional_parameter_sha256 is None
        else {
            "version": REGIONAL_PARAMETER_IDENTITY_VERSION,
            "sha256": result.regional_parameter_sha256,
        }
    )
    if (
        written_manifest["parameters"].get("regional_parameter_identity")
        != expected_identity
    ):
        raise ValueError(
            "Published regional parameter identity differs from the computed result"
        )
    manifest_digest = sha256_file(manifest_path)
    _write_checksum_manifest(destination)
    checksums = json.loads((destination / "checksums.json").read_bytes())
    if (
        checksums.get("run-manifest.json", {}).get("sha256") != manifest_digest
        or sha256_file(manifest_path) != manifest_digest
    ):
        raise ValueError("Validated scientific manifest changed before checksums")
    if any(
        checksums.get(name, {}).get("sha256") != digest
        for name, digest in validated_draws.items()
    ):
        raise ValueError("Validated regional draw file changed before checksums")


def write_multisite_result(
    result: MultisiteRevealsResult, directory: str | Path
) -> Path:
    """Publish a complete immutable bundle without stale files from prior runs."""
    _validated_result_axes(result)
    bootstrap_indices = _bootstrap_snapshot(result)
    draw_bins = _validated_draw_bins(result, bootstrap_indices)
    destination = Path(directory)
    if destination.is_symlink() or (
        destination.exists()
        and (not destination.is_dir() or any(destination.iterdir()))
    ):
        raise FileExistsError(f"Refusing to replace an existing bundle: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(
        prefix=f".{destination.name}.staging-", dir=destination.parent
    ) as staging:
        staged = Path(staging) / "bundle"
        staged.mkdir()
        _write_multisite_files(result, staged, draw_bins, bootstrap_indices)
        if destination.exists():
            # A concurrent new file makes this fail without touching its contents.
            destination.rmdir()
        staged.replace(destination)
    return destination
