"""Outputs serialization for the LRA engine."""

from __future__ import annotations

from collections.abc import Callable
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
from bijux_pollenomics_lra.outputs.atomic import publish_bundle
from bijux_pollenomics_lra.outputs.checksums import (
    _validate_checksum_tree,
    _write_checksum_manifest,
)
from bijux_pollenomics_lra.outputs.csv_axes import validate_indexed_csv_axes
from bijux_pollenomics_lra.outputs.json_values import capture_json, encode_json
from bijux_pollenomics_lra.provenance.content_identity import (
    CONTENT_IDENTITY_VERSION,
    UnsupportedContentIdentity,
    love_content_sha256,
    lra_content_sha256,
    reveals_content_sha256,
    series_content_sha256,
)
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.provenance.paired_handoff import paired_handoff_digests
from bijux_pollenomics_lra.reconstruction.composition import (
    COVARIANCE_EXACT_WORK_BUDGET,
    COVARIANCE_EXACT_ZERO_WORK_BUDGET,
    COVARIANCE_INTEGER_MAX_CELLS,
    COVARIANCE_INTEGER_MAX_OPERAND_BITS,
    COVARIANCE_INTEGER_WORK_BUDGET,
    MAX_COVARIANCE_ENTRIES,
)


class _ArrayArchiveWriter(Protocol):
    """NumPy archive call shared by the supported 1.x and 2.x versions."""

    def __call__(self, file: Path, **arrays: np.ndarray) -> None: ...


def _safe_name(value: object) -> str:
    name = re.sub(r"[^0-9A-Za-z_.-]+", "_", str(value)).strip("_")
    return name or "sample"


def _write_frame(frame: pd.DataFrame, path: Path) -> None:
    index_label = str(frame.index.name or "index")
    validate_indexed_csv_axes(index_label, frame.columns)
    frame.to_csv(path, index=True, index_label=index_label)


def _write_series(series: pd.Series, path: Path) -> None:
    validate_indexed_csv_axes(
        str(series.index.name or "index"), [series.name or "value"]
    )
    series.to_frame(name=series.name or "value").to_csv(
        path, index=True, index_label=str(series.index.name or "index")
    )


def _check_result_destination(directory: str | Path) -> Path:
    """Refuse occupied destinations without modifying the filesystem."""
    destination = Path(directory)
    if destination.is_symlink() or (
        destination.exists()
        and (not destination.is_dir() or any(destination.iterdir()))
    ):
        raise FileExistsError(f"Refusing to replace an existing bundle: {destination}")
    return destination


def _prepare_result_directory(directory: str | Path) -> Path:
    """Recheck the destination immediately before creating result files."""
    destination = _check_result_destination(directory)
    destination.mkdir(parents=True, exist_ok=True)
    return destination


def _content_matches(result: Any, identity: Any) -> bool:
    if result._content_identity is None:
        return False
    try:
        return bool(identity(result) == result._content_identity)
    except UnsupportedContentIdentity:
        return False


def _snapshot_reveals_for_write(
    result: RevealsResult, *, allow_unverified: bool
) -> tuple[RevealsResult, bool]:
    if type(allow_unverified) is not bool:
        raise TypeError("allow_unverified must be boolean")
    result = deepcopy(result)
    verified = _content_matches(result, reveals_content_sha256)
    if not verified and not allow_unverified:
        raise ValueError(
            "REVEALS computation content is unverified or differs from producer identity"
        )
    return result, verified


def _build_reveals_result(
    result: RevealsResult, directory: str | Path, *, allow_unverified: bool = False
) -> Path:
    """Write REVEALS table, K factors, samples, provenance, and checksums."""
    _check_result_destination(directory)
    result, verified = _snapshot_reveals_for_write(
        result, allow_unverified=allow_unverified
    )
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
                "computation_content_identity": (
                    {
                        "version": CONTENT_IDENTITY_VERSION,
                        "sha256": result._content_identity,
                    }
                    if verified
                    else {"status": "unverified"}
                ),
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


def _snapshot_love_for_write(
    result: LoveResult, *, allow_unverified: bool
) -> tuple[LoveResult, bool]:
    if type(allow_unverified) is not bool:
        raise TypeError("allow_unverified must be boolean")
    result = deepcopy(result)
    verified = _content_matches(result, love_content_sha256)
    if not verified and not allow_unverified:
        raise ValueError(
            "LOVE computation content is unverified or differs from producer identity"
        )
    return result, verified


def _build_love_result(
    result: LoveResult, directory: str | Path, *, allow_unverified: bool = False
) -> Path:
    """Write all local reconstruction summaries and diagnostics."""
    _check_result_destination(directory)
    result, verified = _snapshot_love_for_write(
        result, allow_unverified=allow_unverified
    )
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
        diagnostics = []
        for diagnostic in result.diagnostics:
            vector = capture_json(diagnostic.x)
            row = diagnostic.as_dict()
            row["x"] = vector
            diagnostics.append(row)
        (destination / "optimizer_diagnostics.json").write_text(
            encode_json(diagnostics),
            encoding="utf-8",
        )
    for name, value in result.auxiliary.items():
        if isinstance(value, pd.DataFrame):
            _write_frame(value, destination / f"aux_{_safe_name(name)}.csv")
        elif isinstance(value, pd.Series):
            _write_series(value, destination / f"aux_{_safe_name(name)}.csv")
        else:
            (destination / f"aux_{_safe_name(name)}.json").write_text(
                encode_json(value),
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
                "schema_version": (
                    "1.2.0"
                    if result.manifest.parameters.get("effective_options_contract")
                    == "love-effective-options.v1"
                    else "1.1.0"
                    if result.manifest.parameters.get("ring_identity_profile")
                    == "ordered-ring-id-v1"
                    else "1.0.0"
                ),
                **(
                    {
                        "effective_options": {
                            "schema_version": "love-effective-options.v1",
                            "method": result.manifest.parameters["method"],
                            "max_ring": result.manifest.parameters["max_ring"],
                            "distance_weighting": result.manifest.parameters[
                                "distance_weighting"
                            ],
                            "analytical_cover_policy": (
                                result.manifest.parameters["analytical_cover_policy"]
                                if result.method == "analytical"
                                else None
                            ),
                            "optimized_output_policy": (
                                result.manifest.parameters["optimized_output_policy"]
                                if result.method == "optimized"
                                else None
                            ),
                        }
                    }
                    if result.manifest.parameters.get("effective_options_contract")
                    == "love-effective-options.v1"
                    else {}
                ),
                **(
                    {
                        "ring_identity_profile": "ordered-ring-id-v1",
                        "ring_geometry_artifact": "aux_ring_geometry.csv",
                        "ring_identity_scope": "ordered-input-geometry",
                        "ring_indexed_samples": {
                            name: {
                                "axis": 1,
                                "geometry_rows": "within_max_ring in order",
                            }
                            for name in ("cover", "raw_cover", "pollen_percentages")
                            if name in result.samples
                        },
                        **(
                            {"optimizer_diagnostics_axis": "aux_optimizer_axis.csv"}
                            if result.method == "optimized"
                            else {}
                        ),
                    }
                    if result.manifest.parameters.get("ring_identity_profile")
                    == "ordered-ring-id-v1"
                    else {}
                ),
                "result_type": "love",
                "computation_content_identity": (
                    {
                        "version": CONTENT_IDENTITY_VERSION,
                        "sha256": result._content_identity,
                    }
                    if verified
                    else {"status": "unverified"}
                ),
                "method": result.method,
                "primary_artifact": "cover_mean.csv",
                **(
                    {
                        "optimized_output_policy": result.manifest.parameters.get(
                            "optimized_output_policy", "source-compatible-v1"
                        )
                    }
                    if result.method == "optimized"
                    else {}
                ),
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
                                "cover_draw_covariance_integer_work_budget": COVARIANCE_INTEGER_WORK_BUDGET,
                                "cover_draw_covariance_integer_max_operand_bits": COVARIANCE_INTEGER_MAX_OPERAND_BITS,
                                "cover_draw_covariance_integer_max_cells": COVARIANCE_INTEGER_MAX_CELLS,
                                "cover_draw_covariance_max_entries": MAX_COVARIANCE_ENTRIES,
                                "cover_draw_covariance_scope": "descriptive fraction-squared covariance of complete valid conditioned draws within each supported ring; exact rational and bounded integer work budgets are shared in ring order. When neither exact path applies, constant-column zeros and separately certified zeros remain available; other values are missing. Floating-point zero screening is not bounded by the exact work budget.",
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
    regional_copy = replace(result.regional, manifest=regional_manifest, samples=copied)
    object.__setattr__(
        regional_copy, "_content_identity", result.regional._content_identity
    )
    local_copy = replace(result.local, manifest=local_manifest)
    object.__setattr__(local_copy, "_content_identity", result.local._content_identity)
    paired_copy = replace(
        result,
        manifest=parent,
        regional=regional_copy,
        local=local_copy,
    )
    object.__setattr__(paired_copy, "_content_identity", result._content_identity)
    return paired_copy


def _build_lra_result(
    result: LRAResult, directory: str | Path, *, allow_unverified: bool = False
) -> Path:
    """Write a paired result, checking retained regional handoff identity.

    Current coupled results snapshot the retained regional draws and compare
    their handoff to both recorded local input identities before writing. A
    legacy manifest without handoff metadata and an unretained handoff cannot
    establish that comparison. This is an internal consistency check, not
    source authentication or protection for unrelated mutable tables or files.
    """
    _check_result_destination(directory)
    if type(allow_unverified) is not bool:
        raise TypeError("allow_unverified must be boolean")
    result = _snapshot_paired_result(deepcopy(result))
    verified = _content_matches(result, lra_content_sha256)
    if not verified and not allow_unverified:
        raise ValueError(
            "LRA computation content is unverified or differs from producer identity"
        )
    result.regional, regional_verified = _snapshot_reveals_for_write(
        result.regional, allow_unverified=allow_unverified
    )
    result.local, local_verified = _snapshot_love_for_write(
        result.local, allow_unverified=allow_unverified
    )
    verified = verified and regional_verified and local_verified
    destination = _prepare_result_directory(directory)
    _build_reveals_result(
        result.regional,
        destination / "regional_reveals",
        allow_unverified=allow_unverified,
    )
    _build_love_result(
        result.local, destination / "local_love", allow_unverified=allow_unverified
    )
    result.manifest.write(destination / "run_manifest.json")
    (destination / "product_manifest.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "product_type": "bijux-pollenomics-lra",
                "computation_content_identity": (
                    {
                        "version": CONTENT_IDENTITY_VERSION,
                        "sha256": result._content_identity,
                    }
                    if verified
                    else {"status": "unverified"}
                ),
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


def _build_lra_series_result(
    result: LRASeriesResult, directory: str | Path, *, allow_unverified: bool = False
) -> Path:
    """Write one directory per coordinate plus a series index."""
    _check_result_destination(directory)
    if type(allow_unverified) is not bool:
        raise TypeError("allow_unverified must be boolean")
    result = deepcopy(result)
    verified = _content_matches(result, series_content_sha256)
    if not verified and not allow_unverified:
        raise ValueError(
            "LRA series computation content is unverified or differs from producer identity"
        )
    for run in result.runs.values():
        checked = _snapshot_paired_result(run)
        _, regional_verified = _snapshot_reveals_for_write(
            checked.regional, allow_unverified=allow_unverified
        )
        _, local_verified = _snapshot_love_for_write(
            checked.local, allow_unverified=allow_unverified
        )
        parent_verified = _content_matches(checked, lra_content_sha256)
        if not parent_verified and not allow_unverified:
            raise ValueError(
                "LRA computation content is unverified or differs from producer identity"
            )
        verified = verified and parent_verified and regional_verified and local_verified
    destination = _prepare_result_directory(directory)
    index: list[dict[str, Any]] = []
    for coordinate, run in result.runs.items():
        relative = Path("samples") / _safe_name(coordinate)
        _build_lra_result(
            run, destination / relative, allow_unverified=allow_unverified
        )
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
    (destination / "computation_content_identity.json").write_text(
        json.dumps(
            {"version": CONTENT_IDENTITY_VERSION, "sha256": result._content_identity}
            if verified
            else {"status": "unverified"},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    result.manifest.write(destination / "run_manifest.json")
    _write_checksum_manifest(destination)
    return destination


def _require_staged_members(directory: Path, kind: str, result: Any) -> None:
    """Check the complete output layout against the captured result."""
    required = {
        "reveals": (
            "reconstruction.csv",
            "deposition_factors.csv",
            "run_manifest.json",
            "result_contract.json",
            "checksums.json",
        ),
        "love": (
            "cover_mean.csv",
            "run_manifest.json",
            "result_contract.json",
            "checksums.json",
        ),
        "paired": ("run_manifest.json", "product_manifest.json", "checksums.json"),
        "series": (
            "run_manifest.json",
            "series_index.json",
            "computation_content_identity.json",
            "checksums.json",
        ),
    }[kind]
    if any(not (directory / name).is_file() for name in required):
        raise ValueError("Staged bundle is missing required output members")
    if kind in ("reveals", "love"):
        contract = json.loads(
            (directory / "result_contract.json").read_text(encoding="utf-8")
        )
        primary = "reconstruction.csv" if kind == "reveals" else "cover_mean.csv"
        if (
            not isinstance(contract, dict)
            or contract.get("result_type") != kind
            or contract.get("primary_artifact") != primary
        ):
            raise ValueError("Staged result contract is invalid")
        samples_expected = (
            result.samples is not None if kind == "reveals" else bool(result.samples)
        )
        if (directory / "monte_carlo_samples.npz").is_file() != samples_expected:
            raise ValueError("Staged bundle retained-sample output differs")
        if kind == "love":
            files = [f"cover_{_safe_name(name)}.csv" for name in result.cover]
            files += [
                f"pollen_percentages_{_safe_name(name)}.csv"
                for name in result.pollen_percentages
            ]
            files += [
                f"aux_{_safe_name(name)}.{('csv' if isinstance(value, (pd.DataFrame, pd.Series)) else 'json')}"
                for name, value in result.auxiliary.items()
            ]
            files += [
                name
                for name, value in (
                    ("outliers.csv", result.outlier),
                    ("outliers_quantiles.csv", result.outlier_quantile),
                    ("objective_values.csv", result.objective_values),
                )
                if value is not None
            ]
            if result.diagnostics:
                files.append("optimizer_diagnostics.json")
            if len(files) != len(set(files)) or any(
                not (directory / name).is_file() for name in files
            ):
                raise ValueError(
                    "Staged LOVE output is incomplete or has colliding names"
                )
    elif kind == "paired":
        _require_staged_members(
            directory / "regional_reveals", "reveals", result.regional
        )
        _require_staged_members(directory / "local_love", "love", result.local)
    else:
        index = json.loads(
            (directory / "series_index.json").read_text(encoding="utf-8")
        )
        if not isinstance(index, list) or len(index) != len(result.runs):
            raise ValueError("Staged series index differs from the computed runs")
        seen: set[str] = set()
        for item, (coordinate, run) in zip(index, result.runs.items(), strict=True):
            if not isinstance(item, dict) or item.get("coordinate") != coordinate:
                raise ValueError("Staged series entry differs from the computed runs")
            expected = Path("samples") / _safe_name(coordinate)
            if (
                item.get("path") != str(expected)
                or item.get("manifest") != str(expected / "run_manifest.json")
                or str(expected) in seen
            ):
                raise ValueError("Staged series child is missing or misidentified")
            seen.add(str(expected))
            _require_staged_members(directory / expected, "paired", run)


def _validate_staged_bundle(directory: Path, kind: str, result: Any) -> None:
    """Require result-specific child inventories and validate every manifest.

    The layout check decides which children are bundles; the checksum walker
    does not infer bundle ownership from arbitrary nested directories.
    """
    _require_staged_members(directory, kind, result)
    _validate_checksum_tree(directory)


def _publish_result(
    result: Any,
    directory: str | Path,
    kind: str,
    builder: Callable[..., Path],
    *,
    allow_unverified: bool,
) -> Path:
    captured: Any = None

    def build(stage: Path) -> None:
        nonlocal captured
        captured = deepcopy(result)
        builder(captured, stage, allow_unverified=allow_unverified)

    def validate(stage: Path) -> None:
        _validate_staged_bundle(stage, kind, captured)

    return publish_bundle(directory, build, validate)


def write_reveals_result(
    result: RevealsResult, directory: str | Path, *, allow_unverified: bool = False
) -> Path:
    return _publish_result(
        result,
        directory,
        "reveals",
        _build_reveals_result,
        allow_unverified=allow_unverified,
    )


def write_love_result(
    result: LoveResult, directory: str | Path, *, allow_unverified: bool = False
) -> Path:
    return _publish_result(
        result, directory, "love", _build_love_result, allow_unverified=allow_unverified
    )


def write_lra_result(
    result: LRAResult, directory: str | Path, *, allow_unverified: bool = False
) -> Path:
    return _publish_result(
        result,
        directory,
        "paired",
        _build_lra_result,
        allow_unverified=allow_unverified,
    )


def write_lra_series_result(
    result: LRASeriesResult, directory: str | Path, *, allow_unverified: bool = False
) -> Path:
    return _publish_result(
        result,
        directory,
        "series",
        _build_lra_series_result,
        allow_unverified=allow_unverified,
    )
