"""Outputs serialization for the LRA engine."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import re
from typing import Any, Protocol, cast

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.results import (
    LoveResult,
    LRAResult,
    LRASeriesResult,
    RevealsResult,
)
from bijux_pollenomics_lra.outputs.checksums import _write_checksum_manifest
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.provenance.paired_handoff import paired_handoff_digests
from bijux_pollenomics_lra.reconstruction.composition import (
    COVARIANCE_EXACT_WORK_BUDGET,
    COVARIANCE_EXACT_ZERO_WORK_BUDGET,
    MAX_COVARIANCE_ENTRIES,
)


class _ArrayArchiveWriter(Protocol):
    """NumPy archive call shared by the supported 1.x and 2.x versions."""

    def __call__(self, file: Path, **arrays: np.ndarray) -> None: ...


def _safe_name(value: object) -> str:
    name = re.sub(r"[^0-9A-Za-z_.-]+", "_", str(value)).strip("_")
    return name or "sample"


def _write_frame(frame: pd.DataFrame, path: Path) -> None:
    frame.to_csv(path, index=True, index_label=str(frame.index.name or "index"))


def _write_series(series: pd.Series, path: Path) -> None:
    series.to_frame(name=series.name or "value").to_csv(
        path, index=True, index_label=str(series.index.name or "index")
    )


def _prepare_result_directory(directory: str | Path) -> Path:
    """Refuse existing bundle members before writing any result files."""
    destination = Path(directory)
    if destination.is_symlink() or (
        destination.exists()
        and (not destination.is_dir() or any(destination.iterdir()))
    ):
        raise FileExistsError(f"Refusing to replace an existing bundle: {destination}")
    destination.mkdir(parents=True, exist_ok=True)
    return destination


def write_reveals_result(result: RevealsResult, directory: str | Path) -> Path:
    """Write REVEALS table, K factors, samples, provenance, and checksums."""
    destination = _prepare_result_directory(directory)
    result.table.to_csv(destination / "reconstruction.csv", index=False)
    _write_series(result.deposition, destination / "deposition_factors.csv")
    if result.samples is not None:
        np.savez_compressed(
            destination / "monte_carlo_samples.npz", cover=result.samples
        )
    result.manifest.write(destination / "run_manifest.json")
    (destination / "result_contract.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "result_type": "reveals",
                "primary_artifact": "reconstruction.csv",
                "units": {"cover": "percent", "distance": "metre"},
                "taxon_statistic_column_pattern": "<taxon>.<mean|median|q90|q10|sd>",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    _write_checksum_manifest(destination)
    return destination


def write_love_result(result: LoveResult, directory: str | Path) -> Path:
    """Write all local reconstruction summaries and diagnostics."""
    destination = _prepare_result_directory(directory)
    for statistic, frame in result.cover.items():
        _write_frame(frame, destination / f"cover_{_safe_name(statistic)}.csv")
    for statistic, frame in result.pollen_percentages.items():
        _write_frame(
            frame,
            destination / f"pollen_percentages_{_safe_name(statistic)}.csv",
        )
    if result.outlier is not None:
        _write_series(
            result.outlier.rename("mean_outlier_taxa"), destination / "outliers.csv"
        )
    if result.outlier_quantile is not None:
        _write_series(
            result.outlier_quantile.rename("outlier_taxa_by_quantiles"),
            destination / "outliers_quantiles.csv",
        )
    if result.objective_values is not None:
        _write_frame(result.objective_values, destination / "objective_values.csv")
    if result.diagnostics:
        (destination / "optimizer_diagnostics.json").write_text(
            json.dumps(
                [diagnostic.as_dict() for diagnostic in result.diagnostics], indent=2
            )
            + "\n",
            encoding="utf-8",
        )
    for name, value in result.auxiliary.items():
        if isinstance(value, pd.DataFrame):
            _write_frame(value, destination / f"aux_{_safe_name(name)}.csv")
        elif isinstance(value, pd.Series):
            _write_series(value, destination / f"aux_{_safe_name(name)}.csv")
        else:
            (destination / f"aux_{_safe_name(name)}.json").write_text(
                json.dumps(value, indent=2, default=str) + "\n",
                encoding="utf-8",
            )
    if result.samples:
        # NumPy 2.2 added a reserved allow_pickle keyword. Engine sample names
        # are array entries and this call also supports NumPy 1.26, where that
        # keyword would silently create an unwanted array in the archive.
        archive_writer = cast(_ArrayArchiveWriter, np.savez_compressed)
        archive_writer(destination / "monte_carlo_samples.npz", **result.samples)
    result.manifest.write(destination / "run_manifest.json")
    (destination / "result_contract.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "result_type": "love",
                "method": result.method,
                "primary_artifact": "cover_mean.csv",
                "units": {
                    "cover": "fraction",
                    "pollen_percentages": "percent",
                    "distance": "metre",
                },
                "cover_is_not_clipped": result.method == "analytical"
                and result.manifest.parameters.get(
                    "analytical_cover_policy", "source-raw"
                )
                == "source-raw",
                **(
                    {
                        "analytical_cover_policy": result.manifest.parameters.get(
                            "analytical_cover_policy", "source-raw"
                        ),
                        "raw_cover_is_not_clipped": True,
                        "outlier_basis": "raw-analytical-cover",
                        **(
                            {
                                "cover_draw_covariance_artifact": "aux_cover_draw_covariance.csv",
                                "cover_draw_covariance_ddof": 1,
                                "cover_draw_covariance_exact_work_budget": COVARIANCE_EXACT_WORK_BUDGET,
                                "cover_draw_covariance_exact_zero_work_budget": COVARIANCE_EXACT_ZERO_WORK_BUDGET,
                                "cover_draw_covariance_max_entries": MAX_COVARIANCE_ENTRIES,
                                "cover_draw_covariance_scope": "descriptive fraction-squared covariance of complete valid conditioned draws within each supported ring; the exact work budget is shared in ring order. After exhaustion, constant-column zeros and separately certified zeros remain available; other values are missing. Floating-point zero screening is not bounded by the exact work budget.",
                            }
                            if "cover_draw_covariance" in result.auxiliary
                            else {}
                        ),
                        **(
                            {
                                "cover_draw_covariance_status": "not_computed_resource_limit",
                                "cover_draw_covariance_disposition_artifact": "aux_cover_draw_covariance_disposition.json",
                            }
                            if "cover_draw_covariance_disposition" in result.auxiliary
                            else {}
                        ),
                        **(
                            {
                                "raw_outlier_draw_accounting_artifact": "aux_raw_outlier_draw_accounting.csv"
                            }
                            if "raw_outlier_draw_accounting" in result.auxiliary
                            else {}
                        ),
                        **(
                            {
                                "raw_mean_cell_status_artifact": "aux_raw_mean_cell_status.csv"
                            }
                            if "raw_mean_cell_status" in result.auxiliary
                            else {}
                        ),
                        **(
                            {
                                "cover_conditioning": "valid-draws-per-ring",
                                "cover_draw_status_artifact": "aux_cover_draw_status.csv",
                                "cover_draw_accounting_artifact": "aux_cover_draw_accounting.csv",
                            }
                            if result.manifest.parameters.get("cover_conditioning")
                            == "valid-draws-per-ring"
                            else {}
                        ),
                    }
                    if result.method == "analytical"
                    else {}
                ),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    _write_checksum_manifest(destination)
    return destination


def _snapshot_paired_result(result: LRAResult) -> LRAResult:
    """Bind retained handoff to copied manifests and copied written samples.

    This checks retained regional draws, not mutable result tables or source
    authentication. Unretained handoffs cannot be rechecked at write time.
    """
    parent = deepcopy(result.manifest)
    regional_manifest = deepcopy(result.regional.manifest)
    local_manifest = deepcopy(result.local.manifest)
    parameters = parent.parameters
    handoff = parameters.get("regional_draw_handoff")
    if handoff is None:
        if any(
            key in parameters
            for key in ("regional_child_manifest_sha256", "local_child_manifest_sha256")
        ):
            raise ValueError("Paired regional handoff declaration is missing")
        return result
    if type(handoff) is not bool:
        raise ValueError("Paired regional handoff declaration is invalid")
    if handoff is not None:
        for name, manifest in (
            ("regional", regional_manifest),
            ("local", local_manifest),
        ):
            expected = parameters.get(f"{name}_child_manifest_sha256")
            if expected != sha256_object(manifest.scientific_identity()):
                raise ValueError(f"Paired {name} child manifest differs")
    if (
        parameters.get("couple_regional_draws") is not handoff
        or local_manifest.parameters.get("paired_regional_cover_draws") is not handoff
        or ("regional_cover_draws" in local_manifest.inputs) != handoff
    ):
        raise ValueError("Paired regional handoff declaration contradicts local input")
    samples = result.regional.samples
    copied = samples
    if handoff:
        if samples is not None:
            if type(samples) is not np.ndarray or samples.dtype.kind != "f":
                raise ValueError("Retained regional samples have unsupported type")
            copied = np.array(samples, copy=True, order="K")
        reveals = parameters.get("reveals")
        love = parameters.get("love")
        if not isinstance(reveals, dict) or not isinstance(love, dict):
            raise ValueError("Paired regional handoff configuration is missing")
        retained = reveals.get("retain_samples")
        repeats = love.get("repeats")
        if type(retained) is not bool or type(repeats) is not int or repeats < 1:
            raise ValueError("Paired regional handoff configuration is invalid")
        if retained and copied is None:
            raise ValueError("Declared retained regional samples are missing")
        if copied is not None:
            if copied.ndim != 3 or copied.shape[0] != 1 or copied.shape[1] < repeats:
                raise ValueError("Retained regional handoff sample axes differ")
            draws = copied[0, :repeats, :] / 100
            expected = local_manifest.inputs.get("regional_cover_draws")
            typed = local_manifest.parameters.get("typed_input_identity", {})
            digests = typed.get("digests", {}) if isinstance(typed, dict) else {}
            canonical, typed_digest = paired_handoff_digests(draws)
            if (
                expected != canonical
                or not isinstance(digests, dict)
                or digests.get("regional_cover_draws") != typed_digest
            ):
                raise ValueError("Retained regional handoff differs from local input")
    return replace(
        result,
        manifest=parent,
        regional=replace(result.regional, manifest=regional_manifest, samples=copied),
        local=replace(result.local, manifest=local_manifest),
    )


def write_lra_result(result: LRAResult, directory: str | Path) -> Path:
    """Write a paired result, checking retained regional handoff identity.

    Current coupled results snapshot the retained regional draws and compare
    their handoff to both recorded local input identities before writing. A
    legacy manifest without handoff metadata and an unretained handoff cannot
    establish that comparison. This is an internal consistency check, not
    source authentication or protection for unrelated mutable tables or files.
    """
    result = _snapshot_paired_result(result)
    destination = _prepare_result_directory(directory)
    write_reveals_result(result.regional, destination / "regional_reveals")
    write_love_result(result.local, destination / "local_love")
    result.manifest.write(destination / "run_manifest.json")
    (destination / "product_manifest.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "product_type": "bijux-pollenomics-lra",
                "stages": [
                    {
                        "name": "regional_reveals",
                        "path": "regional_reveals",
                        "primary": "regional_reveals/reconstruction.csv",
                    },
                    {
                        "name": "local_love",
                        "path": "local_love",
                        "primary": "local_love/cover_mean.csv",
                    },
                ],
                "producer": {
                    "distribution": "bijux-pollenomics-lra",
                    "version": result.manifest.package_version,
                },
                "reference": {
                    "package": result.manifest.reference_package,
                    "version": result.manifest.reference_version,
                    "source_sha256": result.manifest.reference_archive_sha256,
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    _write_checksum_manifest(destination)
    return destination


def write_lra_series_result(result: LRASeriesResult, directory: str | Path) -> Path:
    """Write one directory per coordinate plus a series index."""
    destination = _prepare_result_directory(directory)
    index: list[dict[str, Any]] = []
    for coordinate, run in result.runs.items():
        relative = Path("samples") / _safe_name(coordinate)
        write_lra_result(run, destination / relative)
        index.append(
            {
                "coordinate": coordinate,
                "path": str(relative),
                "manifest": str(relative / "run_manifest.json"),
            }
        )
    (destination / "series_index.json").write_text(
        json.dumps(index, indent=2) + "\n", encoding="utf-8"
    )
    result.manifest.write(destination / "run_manifest.json")
    _write_checksum_manifest(destination)
    return destination
