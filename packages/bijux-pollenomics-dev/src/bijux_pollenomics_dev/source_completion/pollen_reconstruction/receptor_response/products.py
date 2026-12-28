"""Publish and independently reopen private receptor response products."""

from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter
from bijux_pollenomics.evidence.source_custody import checked_directory
from bijux_pollenomics_lra.dispersal import kernels
from bijux_pollenomics_lra.reconstruction import regional

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from . import operators, sources

_MAX_PRODUCT_BYTES = 16_000_000


def _controls(repository: Path) -> dict[str, Any]:
    controls = {}
    for module, package in (
        (sources, "dev"),
        (operators, "dev"),
        (kernels, "lra"),
        (regional, "lra"),
    ):
        name = f"packages/bijux-pollenomics-{package}/src/{module.__name__.replace('.', '/')}.py"
        if module.__file__ is None:
            raise ValueError("Receptor code source is unavailable")
        body = read_regular_file(repository / name, max_bytes=_MAX_PRODUCT_BYTES)
        if (
            read_regular_file(
                Path(module.__file__).resolve(), max_bytes=_MAX_PRODUCT_BYTES
            )
            != body
        ):
            raise ValueError(
                "Receptor imported code differs from the declared checkout"
            )
        controls[name] = sha256(body).hexdigest()
    return {
        "repository_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repository, text=True
        ).strip(),
        "checked_code_sha256": controls,
    }


def _derive(
    repository: Path, bridge: Path
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    controls = _controls(repository)
    evidence = sources.read_evidence(repository, bridge)
    functions, comparisons = operators.compare(evidence.transfer.case)
    if (
        sources.read_evidence(repository, bridge) != evidence
        or _controls(repository) != controls
    ):
        raise ValueError("Receptor source authority changed during assessment")
    products = {
        "deposition-regimes.parquet": evidence.regimes,
        "response-functions.parquet": functions,
        "same-count-response.parquet": comparisons,
    }
    manifest = {
        "schema_version": "swedish-receptor-response-support.v1",
        "source_identity": evidence.provenance,
        "execution": controls,
        "scope": "Private conditional Bussjösjön comparison and separate LandClim I period evidence.",
        "raw_source_redistribution_authorized": False,
        "eligible_historical_response_periods": 0,
        "withheld_workbook_period_claims": len(evidence.regimes),
        "distinct_matching_source_row_positions": len(evidence.regimes) // 10,
        "newly_admitted_regional_non_lake_profiles": 0,
        "newly_admitted_local_non_lake_profiles": 0,
        "conditional_scope": {
            "native_dataset_id": evidence.transfer.case["native_dataset_id"],
            "native_chronology_id": evidence.transfer.case["chronology_id"],
            "case": evidence.transfer.case["scenario"],
            "windows": len(evidence.transfer.case["results"]),
            "taxa": len(evidence.transfer.case["parameter_taxa"]),
            "response_method": "DISQOVER 0.9.14 gpm neutral branch conventions",
            "lake": "source lake LOESS integral; disk radius 69 m",
            "peat": "source point GPM annulus; inner distance = diameter (138 m)",
            "wind_m_s": list(operators.WINDS_M_S),
            "wind_authority": "scenario inputs; historical wind height and direction unqualified",
            "cutoff_m": list(operators.CUTOFFS_M),
            "tail_scope": "Separate neutral isotropic displacement law, uniform disk, monotone survival at C ± r; excludes donor composition and cross-border provenance.",
            "tail_coefficients": {
                "diffusion": operators.DIFFUSION,
                "turbulence": operators.TURBULENCE,
            },
            "normalization": "same conditional panel and declared sparse-zero hypothesis; cover in percent and contrast in percentage points",
            "attribution": "No historical transition, eligible physical receiver, wind calibration, open-land fraction or cereal measurement established.",
        },
        "product_rows": {name: len(rows) for name, rows in products.items()},
    }
    return products, manifest


def _parquet(rows: list[dict[str, Any]]) -> bytes:
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    table = pa.Table.from_pylist(rows).replace_schema_metadata(
        {b"purpose": b"private_receptor_review"}
    )
    stream = pa.BufferOutputStream()
    pq.write_table(table, stream, compression="snappy", use_dictionary=False)
    return bytes(stream.getvalue().to_pybytes())


def _reopen(body: bytes, rows: list[dict[str, Any]]) -> None:
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    observed = pq.read_table(pa.BufferReader(body))
    expected = pa.Table.from_pylist(rows).replace_schema_metadata(
        {b"purpose": b"private_receptor_review"}
    )
    if not observed.equals(expected, check_metadata=True):
        raise ValueError(
            "Receptor product differs from independent source-bound comparison"
        )


def _manifest_bytes(manifest: dict[str, Any]) -> bytes:
    return (
        json.dumps(manifest, indent=2, allow_nan=False, sort_keys=True) + "\n"
    ).encode()


def publish(repository: Path, bridge: Path, output: Path) -> None:
    """Write new private response members with their source and product identities."""
    output = require_absent_artifact_output(repository, output)
    products, manifest = _derive(repository, bridge)
    members = {name: _parquet(rows) for name, rows in products.items()}
    for name, body in members.items():
        _reopen(body, products[name])
    manifest["product_sha256"] = {
        name: sha256(body).hexdigest() for name, body in members.items()
    }
    members["manifest.json"] = _manifest_bytes(manifest)
    with OwnedTreeWriter(
        output, max_bytes=_MAX_PRODUCT_BYTES, max_files=len(members)
    ) as writer:
        os.chmod(output, 0o700, follow_symlinks=False)
        for name, body in members.items():
            writer.write_bytes(name, body)
            os.chmod(output / name, 0o600, follow_symlinks=False)
        writer.validate_attachment()


def verify(repository: Path, bridge: Path, output: Path) -> None:
    """Reject altered rows, exact identities or declarations even if rehashed."""
    output = checked_directory(output)
    if output == repository / "artifacts" or not output.is_relative_to(
        repository / "artifacts"
    ):
        raise ValueError("Receptor result must be under private repository artifacts")
    products, manifest = _derive(repository, bridge)
    if {member.name for member in output.iterdir()} != {*products, "manifest.json"}:
        raise ValueError("Receptor product coverage differs")
    observed = read_regular_file(output / "manifest.json", max_bytes=_MAX_PRODUCT_BYTES)
    members = {
        name: read_regular_file(output / name, max_bytes=_MAX_PRODUCT_BYTES)
        for name in products
    }
    manifest["product_sha256"] = {
        name: sha256(body).hexdigest() for name, body in members.items()
    }
    if observed != _manifest_bytes(manifest):
        raise ValueError("Receptor assessment authority differs")
    for name, body in members.items():
        _reopen(body, products[name])
