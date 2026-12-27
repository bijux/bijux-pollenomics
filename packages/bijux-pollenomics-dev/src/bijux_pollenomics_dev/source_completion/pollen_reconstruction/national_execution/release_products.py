"""Publish and independently read back bounded private national execution peers."""

from __future__ import annotations

from collections.abc import Sequence
from hashlib import sha256
import html
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.core.filesystem.namespaces import validate_regular_namespace
from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ...pollen_count_balance.products import csv_bytes
from ...swedish_source_use.neotoma_json import decode_neotoma_source, native_json_text
from .execution import ObservationBatch
from .observed_workers import ObservedProduct
from .planning import reconcile_native_frame
from .source_preparation import PreparedObservations


def work_plan_bytes(rows: list[dict[str, Any]], provenance: dict[str, str]) -> bytes:
    """Serialize declared request identities; a row is not evidence of a model fit."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    table = pa.Table.from_pylist(rows)
    table = table.replace_schema_metadata(
        {key.encode(): value.encode() for key, value in provenance.items()}
    )
    stream = pa.BufferOutputStream()
    pq.write_table(table, stream, compression="snappy", use_dictionary=False)
    return bytes(stream.getvalue().to_pybytes())


def publish_release(
    repository: Path,
    output: Path,
    prepared: PreparedObservations,
    batch: ObservationBatch,
    *,
    request_rows: list[dict[str, Any]],
    completeness: dict[str, Any],
    scenarios: dict[str, Any],
    rerun_manifest: dict[str, Any],
    runtime_rows: list[dict[str, Any]],
    command: Sequence[str],
    expected_parent: tuple[int, int],
) -> dict[str, Any]:
    """Use a validated parent anchor and retain actual source-use conditions.

    Precondition: preparation and execution belong to the same fresh guarded
    run. This lower-level publisher cannot turn a fabricated preparation object
    or cached purpose label into source-use permission.
    """
    destination = require_absent_artifact_output(repository, output)
    parent = destination.parent.stat(follow_symlinks=False)
    if (parent.st_dev, parent.st_ino) != expected_parent:
        raise ValueError("National output parent changed during source preparation")
    prepared.assert_unchanged()
    native_audit = reconcile_native_frame(prepared.native, prepared.frame)
    if not native_audit["equal"]:
        raise ValueError("National release differs from independent native owners")
    expected_sites = {site for site, _country in prepared.frame.sites}
    returned_sites = [product.site_id for product in batch.products]
    if (
        batch.failures
        or batch.not_attempted
        or len(returned_sites) != len(set(returned_sites))
        or set(returned_sites) != expected_sites
    ):
        raise ValueError("National products do not cover the declared native sites")
    chronology = decode_neotoma_source(prepared.chronology_bytes)
    peers: dict[str, bytes] = {
        "work-plan.parquet": work_plan_bytes(
            request_rows,
            {
                "register_sha256": prepared.frame.register_sha256,
                "source_snapshot": prepared.frame.source_snapshot,
                "scope": "private_declared_requests_and_source_depth_products;not_national_fitted_cover",
            },
        ),
        "completeness.json": native_json_text(completeness).encode(),
        "rerun-manifest.json": native_json_text(rerun_manifest).encode(),
        "runtime-comparison.csv": csv_bytes(runtime_rows),
        "source-scenarios.json": native_json_text(scenarios).encode(),
        "source-use.json": native_json_text(
            {
                "counts_and_metadata": decode_neotoma_source(prepared.authority_bytes),
                "chronology_authorities": chronology["authorities"],
                "chronology_refusals": chronology["refusals"],
                "scope": "separately assessed observed-profile classes;no_public_release_or_regional_local_fit_grant",
            }
        ).encode(),
    }
    links = []
    for product in sorted(batch.products, key=lambda product: product.site_id):
        prefix = f"sites/{product.site_id}/"
        peers[prefix + "status.json"] = product.summary_bytes
        for name, content in product.peers:
            peers[prefix + name] = content
        site = decode_neotoma_source(product.summary_bytes)["site"]
        links.append(
            f"<tr><td>{product.site_id}</td><td>{html.escape('|'.join(site['country_codes']))}</td>"
            f'<td><a href="{prefix}native-depth.svg">native-depth observations</a></td>'
            f'<td><a href="{prefix}unavailable-events.svg">unavailable age/class events</a></td>'
            f'<td><a href="{prefix}status.json">source-qualified status</a></td></tr>'
        )
    peers["index.html"] = (
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>Swedish national source execution</title>'
        "<h1>Swedish national source execution</h1><p>Private permitted native-depth observations and complete request dispositions. "
        "No national REVEALS/LOVE fit, approved ecological crosswalk, selected chronology, original terrestrial denominator, or human scientific admission is established.</p>"
        "<p>Source sites and repeated archive editions are not independently verified physical cores. Blank or unreported source values are not measured zeros. "
        "Open vegetation, cereals and residual quantities remain unavailable where their prerequisites are unqualified.</p>"
        "<p>One frozen source edition was used; no second authorized edition was compared. Source-use conditions and private export limitations remain in source-use.json.</p>"
        '<p><a href="work-plan.parquet">Declared work plan</a> | <a href="completeness.json">Completeness</a> | '
        '<a href="rerun-manifest.json">Rerun identities</a> | <a href="runtime-comparison.csv">Measured runtime comparison</a></p>'
        "<table><thead><tr><th>Native site</th><th>Country disposition</th><th>Supported observations</th><th>Unavailable scientific output</th><th>Status</th></tr></thead><tbody>"
        + "".join(links)
        + "</tbody></table></html>\n"
    ).encode()
    metadata = {
        "schema": "swedish-national-source-execution.v1",
        "command": list(command),
        "source_snapshot": prepared.frame.source_snapshot,
        "register_sha256": prepared.frame.register_sha256,
        "input_sha256": dict(prepared.input_pins),
        "native_owner_audit": native_audit,
        "declared_native_sites": list(prepared.native.sites),
        "site_owners": {
            str(product.site_id): product.native_owner_sha256
            for product in batch.products
        },
        "site_products": {
            str(product.site_id): product.identity for product in batch.products
        },
        "scientific_admission": False,
        "second_source_edition_compared": False,
        "scope": "private_engineering_release;no_public_source_release_or_fitted_national_cover",
        "product_sha256": {
            name: sha256(content).hexdigest() for name, content in sorted(peers.items())
        },
    }
    peers["manifest.json"] = native_json_text(metadata).encode()
    with OwnedTreeWriter(
        destination,
        max_bytes=sum(map(len, peers.values())),
        max_files=len(peers),
        private=True,
        expected_parent=expected_parent,
    ) as writer:
        for name, content in sorted(peers.items()):
            writer.write_bytes(name, content)
        prepared.assert_unchanged()
        writer.validate_publication_attachment(destination)
    return {"manifest_sha256": sha256(peers["manifest.json"]).hexdigest(), **metadata}


def read_release(output: Path, *, trusted_manifest_sha256: str) -> dict[str, Any]:
    """Read back actual rows and links; this verifies custody, not new permission."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    manifest_bytes = read_regular_file(
        output / "manifest.json", max_bytes=16 * 1024 * 1024
    )
    if sha256(manifest_bytes).hexdigest() != trusted_manifest_sha256:
        raise ValueError("National release manifest differs from its trusted pin")
    manifest = decode_neotoma_source(manifest_bytes)
    pins = manifest["product_sha256"]
    validate_regular_namespace(
        output,
        set(pins) | {"manifest.json"},
        max_files=16384,
        max_bytes=2 * 1024 * 1024 * 1024,
    )
    for name, digest in pins.items():
        if (output / name).stat(follow_symlinks=False).st_mode & 0o077:
            raise ValueError("National release peer no longer has private modes")
        if (
            sha256(
                read_regular_file(output / name, max_bytes=512 * 1024 * 1024)
            ).hexdigest()
            != digest
        ):
            raise ValueError("National release peer bytes changed")
    required = {
        "work-plan.parquet",
        "completeness.json",
        "rerun-manifest.json",
        "runtime-comparison.csv",
        "index.html",
        "source-use.json",
    }
    if not required <= pins.keys():
        raise ValueError("National release is missing governed peers")
    plan_bytes = read_regular_file(
        output / "work-plan.parquet", max_bytes=64 * 1024 * 1024
    )
    rows = pq.read_table(pa.BufferReader(plan_bytes)).to_pylist()
    request_ids = [row["request_id"] for row in rows]
    if len(request_ids) != len(set(request_ids)):
        raise ValueError("National release repeats a declared request")
    expected = decode_neotoma_source(
        read_regular_file(output / "completeness.json", max_bytes=64 * 1024 * 1024)
    )["request_ids"]
    if set(request_ids) != set(expected) or len(expected) != len(set(expected)):
        raise ValueError("Rendered national plan omits or adds request identities")
    sites = []
    if set(manifest["site_products"]) != {
        str(site) for site in manifest["declared_native_sites"]
    }:
        raise ValueError("National release drops or adds a native site product")
    for site in sorted(manifest["site_products"], key=int):
        summary = read_regular_file(
            output / f"sites/{site}/status.json", max_bytes=8 * 1024 * 1024
        )
        status = decode_neotoma_source(summary)["site"]
        peers = tuple(
            (
                name,
                read_regular_file(
                    output / f"sites/{site}/{name}", max_bytes=512 * 1024 * 1024
                ),
            )
            for name in (
                "native-depth.svg",
                "observations.csv",
                "sample-depth.csv",
                "unavailable-events.svg",
            )
        )
        product = ObservedProduct(
            int(site), manifest["site_owners"][site], summary, peers
        )
        if (
            product.identity != manifest["site_products"][site]
            or status["site_id"] != f"neotoma:site:{site}"
        ):
            raise ValueError("National site product differs from its declared identity")
        sites.append(
            {
                "site_id": site,
                "depth_panel_status": status["depth_panel_status"],
                "age_panel_status": status["age_panel_status"],
            }
        )
    if (
        read_regular_file(output / "manifest.json", max_bytes=16 * 1024 * 1024)
        != manifest_bytes
    ):
        raise ValueError("National release manifest changed during readback")
    return {
        "site_records": sites,
        "request_rows": len(rows),
        "all_peer_hashes_verified": True,
        "scientific_admission": False,
    }
