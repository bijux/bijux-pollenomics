"""Publish and independently read back bounded private national execution peers."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import fields
from hashlib import sha256
import html
from pathlib import Path
import re
from typing import Any

from bijux_pollenomics.analysis.lra.completeness.audit import (
    RunOutcome,
    reconcile_requests,
)
from bijux_pollenomics.analysis.lra.completeness.requests import RunKey
from bijux_pollenomics.analysis.lra.completeness.shards import (
    ShardReceipt,
    declared_shards,
    shards_match,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.core.filesystem.namespaces import validate_regular_namespace
from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ...pollen_count_balance.products import csv_bytes
from ...swedish_source_use.neotoma_json import decode_neotoma_source, native_json_text
from .checkpoints import checkpoint_peers
from .execution import ObservationBatch
from .observed_workers import ObservedProduct
from .planning import reconcile_native_frame
from .source_preparation import PreparedObservations


def _validate_plan_semantics(
    rows: list[dict[str, Any]], complete: dict[str, Any]
) -> tuple[RunKey, ...]:
    keys = []
    outcomes = []
    names = tuple(field.name for field in fields(RunKey))
    for row in rows:
        if (
            not {
                *names,
                "request_id",
                "eligibility",
                "execution",
                "primary_reason",
                "secondary_reasons",
                "publication",
            }
            <= row.keys()
        ):
            raise ValueError("National plan row lacks governed key/outcome fields")
        key = RunKey(**{name: row[name] for name in names})
        if key.identity != row["request_id"]:
            raise ValueError(
                "National plan saved identity differs from its actual axes"
            )
        if not isinstance(row["secondary_reasons"], list):
            raise ValueError("National plan secondary reasons are not a declared list")
        outcome = RunOutcome(
            key,
            row["eligibility"],
            row["execution"],
            row["primary_reason"],
            tuple(row["secondary_reasons"]),
            row["publication"],
        )
        if outcome.publication == "public":
            raise ValueError(
                "Private national invocation did not evaluate public-output authority"
            )
        if key.method != "native_depth_observations" and (
            outcome.eligibility != "ineligible" or outcome.execution != "not_attempted"
        ):
            raise ValueError(
                "Unqualified national scientific request has an admitted outcome"
            )
        keys.append(key)
        outcomes.append(outcome)
    recomputed = reconcile_requests(
        tuple(keys), tuple(keys), tuple(outcomes), tuple(keys)
    )
    if decode_neotoma_source(native_json_text(recomputed)) != complete.get(
        "request_audit"
    ):
        raise ValueError(
            "National plan outcome conservation differs from its recorded audit"
        )
    top = [
        key
        for key in keys
        if key.method
        in {"observations", "regional_applicability", "local_applicability"}
    ]
    top_set = set(top)
    top_audit = reconcile_requests(
        top, top, [outcome for outcome in outcomes if outcome.key in top_set], top
    )
    if decode_neotoma_source(native_json_text(top_audit)) != complete.get(
        "top_level_stage_audit"
    ):
        raise ValueError(
            "National top-level stage conservation differs from recorded counts"
        )
    if (
        complete.get("scientific_admission") is not False
        or type(complete.get("actual_regional_local_fits")) is not int
        or complete["actual_regional_local_fits"] != 0
    ):
        raise ValueError(
            "National observed invocation has an unsupported fitted-model claim"
        )
    components = {
        method: {
            panel: sum(key.method == method and key.panel == panel for key in keys)
            for panel in ("requested_open_vegetation", "requested_cereals")
        }
        for method in ("observed_window_profile", "regional_reveals", "local_love")
    }
    if components != complete.get("component_requests_by_stage"):
        raise ValueError(
            "National component/stage conservation differs from recorded counts"
        )
    if any(key.panel == "requested_residual" for key in keys):
        raise ValueError(
            "A residual was requested without an admitted partition/denominator"
        )
    return tuple(keys)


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
    complete: bool = True,
    geometry_preflight: dict[str, Any] | None = None,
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
    accounted = (
        *returned_sites,
        *batch.not_attempted,
        *(failure.site_id for failure in batch.failures),
    )
    if (
        type(complete) is not bool
        or len(accounted) != len(set(accounted))
        or set(accounted) != expected_sites
        or complete
        and (batch.failures or batch.not_attempted)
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
        "runtime-comparison.csv": csv_bytes(runtime_rows),
        "source-scenarios.json": native_json_text(scenarios).encode(),
        "source-chronology.json": prepared.chronology_bytes,
        "source-use.json": native_json_text(
            {
                "counts_and_metadata": decode_neotoma_source(prepared.authority_bytes),
                "chronology_authorities": chronology["authorities"],
                "chronology_refusals": chronology["refusals"],
                "chronology_unavailability_scope": "Includes actual chronology decisions and not-materialized-after-count-refusal states; independent chronology denial is not inferred.",
                "scope": "separately assessed observed-profile classes;no_public_release_or_regional_local_fit_grant",
            }
        ).encode(),
    }
    if geometry_preflight is not None:
        _validate_receiver_preflight(request_rows, geometry_preflight)
        peers["receiver-geometry-preflight.json"] = native_json_text(
            geometry_preflight
        ).encode()
    for index, receipt in enumerate(rerun_manifest.get("returned_shards", [])):
        if receipt.get("shard_id") != f"shard:{index}":
            raise ValueError("National release shard identities are not canonical")
        peers[f"shards/shard-{index}.json"] = native_json_text(receipt).encode()
    links = []
    checkpoints = {}
    jobs = {job.site_id: job for job in prepared.jobs}
    for product in sorted(batch.products, key=lambda product: product.site_id):
        prefix = f"sites/{product.site_id}/"
        local = checkpoint_peers(jobs[product.site_id], product)
        for name, content in local.items():
            peers[prefix + name] = content
        checkpoints[str(product.site_id)] = {
            "relative_directory": prefix.rstrip("/"),
            "receipt_sha256": sha256(local["receipt.json"]).hexdigest(),
        }
        site = decode_neotoma_source(product.summary_bytes)["site"]
        links.append(
            f"<tr><td>{product.site_id}</td><td>{html.escape('|'.join(site['country_codes']))}</td>"
            f'<td><a href="{prefix}native-depth.svg">native-depth observations</a></td>'
            f'<td><a href="{prefix}unavailable-events.svg">unavailable age/class events</a></td>'
            f'<td><a href="{prefix}status.json">source-qualified status</a></td></tr>'
        )
    peers["rerun-manifest.json"] = native_json_text(
        {**rerun_manifest, "checkpoints": checkpoints}
    ).encode()
    for site in sorted(expected_sites - set(returned_sites)):
        state = (
            "technical_failure"
            if site in {failure.site_id for failure in batch.failures}
            else "not_attempted"
        )
        links.append(
            f"<tr><td>{site}</td><td>retained native owner</td><td>{state}</td><td>unavailable; no product asserted</td><td>see work plan</td></tr>"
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
            str(site): prepared.native.owner_digest(site)
            for site in prepared.native.sites
        },
        "site_products": {
            str(product.site_id): product.identity for product in batch.products
        },
        "scientific_admission": False,
        "execution_complete": complete,
        "not_attempted_sites": list(batch.not_attempted),
        "failed_sites": [failure.site_id for failure in batch.failures],
        "second_source_edition_compared": False,
        "scope": "private_engineering_release;no_public_source_release_or_fitted_national_cover",
        "product_sha256": {
            name: sha256(content).hexdigest() for name, content in sorted(peers.items())
        },
    }
    if geometry_preflight is not None:
        metadata["receiver_geometry_preflight"] = "recorded"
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


def _validate_site_dispositions(
    manifest: dict[str, Any], rows: list[dict[str, Any]]
) -> None:
    """Require one typed disposition per declared owner and consistent plan rows."""
    populations = {}
    for name in ("declared_native_sites", "failed_sites", "not_attempted_sites"):
        values = manifest.get(name)
        if (
            not isinstance(values, list)
            or any(type(site) is not int or site < 1 for site in values)
            or len(values) != len(set(values))
        ):
            raise ValueError(
                "National site dispositions must contain distinct native IDs"
            )
        populations[name] = {str(site) for site in values}
    products = manifest.get("site_products")
    owners = manifest.get("site_owners")
    declared = populations["declared_native_sites"]
    if (
        not isinstance(products, dict)
        or not isinstance(owners, dict)
        or set(owners) != declared
        or not set(products) <= declared
    ):
        raise ValueError("National site product and owner populations differ")
    succeeded = set(products)
    failed = populations["failed_sites"]
    pending = populations["not_attempted_sites"]
    accounted = (*succeeded, *failed, *pending)
    if len(accounted) != len(set(accounted)) or set(accounted) != declared:
        raise ValueError("National site dispositions overlap, omit or add an owner")
    if manifest["execution_complete"] != (not failed and not pending):
        raise ValueError("National completion posture contradicts site dispositions")
    depth = [row for row in rows if row["method"] == "native_depth_observations"]
    outcomes = {
        row["entity_id"].removeprefix("neotoma:site:"): row["execution"]
        for row in depth
    }
    if len(depth) != len(declared) or set(outcomes) != declared:
        raise ValueError("National depth requests do not retain every declared site")
    if (
        any(outcomes[site] != "technical_failure" for site in failed)
        or any(outcomes[site] != "pending" for site in pending)
        or any(outcomes[site] in {"technical_failure", "pending"} for site in succeeded)
    ):
        raise ValueError("National plan outcomes contradict site dispositions")


def _validate_receiver_preflight(
    rows: list[dict[str, Any]], preflight: dict[str, Any]
) -> None:
    """Reconcile private static receiver refusals with the protected request roster."""
    expected = [
        row for row in rows if row["method"] in {"regional_reveals", "local_love"}
    ]
    assessments = preflight.get("dataset_assessments")
    digest = preflight.get("source_protocol_sha256")
    if (
        not isinstance(assessments, dict)
        or set(assessments) != {row["entity_id"] for row in expected}
        or digest is not None
        and (
            not isinstance(digest, str) or re.fullmatch(r"[a-f0-9]{64}", digest) is None
        )
    ):
        raise ValueError("National receiver preflight differs from the native roster")
    reasons = {
        "no_geometry_evidence",
        "foreign_receiver_owner",
        "physical_receiver_identity_unverified",
    }
    statuses = {}
    for entity, findings in assessments.items():
        if not isinstance(findings, list) or not findings:
            raise ValueError("National receiver preflight lacks a receiver disposition")
        recorded = set()
        evidence = []
        for finding in findings:
            if not isinstance(finding, dict) or set(finding) != {
                "status",
                "evidence_ids",
            }:
                raise ValueError(
                    "National receiver preflight contains unsupported evidence"
                )
            status, ids = finding["status"], finding["evidence_ids"]
            if (
                not isinstance(status, str)
                or status not in reasons
                or not isinstance(ids, list)
                or (status == "no_geometry_evidence" and (ids or len(findings) != 1))
                or (
                    status != "no_geometry_evidence"
                    and (digest is None or len(ids) != 1)
                )
                or any(
                    not isinstance(i, str)
                    or re.fullmatch(r"workbook-row:[1-9][0-9]*", i) is None
                    for i in ids
                )
            ):
                raise ValueError(
                    "National receiver preflight contains unsupported evidence"
                )
            recorded.add(status)
            evidence.extend(ids)
        if len(set(evidence)) != len(evidence):
            raise ValueError("National receiver preflight repeats an evidence identity")
        statuses[entity] = recorded
    if any(
        set(row["secondary_reasons"]) & reasons != statuses[row["entity_id"]]
        for row in expected
    ):
        raise ValueError("National receiver preflight disagrees with request outcomes")


def read_release(
    output: Path, *, trusted_manifest_sha256: str, require_complete: bool = True
) -> dict[str, Any]:
    """Read back actual rows and links; this verifies custody, not new permission."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    manifest_bytes = read_regular_file(
        output / "manifest.json", max_bytes=16 * 1024 * 1024
    )
    if sha256(manifest_bytes).hexdigest() != trusted_manifest_sha256:
        raise ValueError("National release manifest differs from its trusted pin")
    manifest = decode_neotoma_source(manifest_bytes)
    if (
        type(require_complete) is not bool
        or type(manifest.get("execution_complete")) is not bool
    ):
        raise ValueError("National release completion posture is invalid")
    if require_complete and not manifest["execution_complete"]:
        raise ValueError(
            "Incomplete national attempt cannot be read as a completed release"
        )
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
    complete = decode_neotoma_source(
        read_regular_file(output / "completeness.json", max_bytes=64 * 1024 * 1024)
    )
    expected = complete["request_ids"]
    if set(request_ids) != set(expected) or len(expected) != len(set(expected)):
        raise ValueError("Rendered national plan omits or adds request identities")
    keys = _validate_plan_semantics(rows, complete)
    if (
        manifest.get("receiver_geometry_preflight") == "recorded"
        and "receiver-geometry-preflight.json" not in pins
    ):
        raise ValueError("National release is missing its declared receiver preflight")
    if "receiver-geometry-preflight.json" in pins:
        preflight = decode_neotoma_source(
            read_regular_file(
                output / "receiver-geometry-preflight.json", max_bytes=16 * 1024 * 1024
            )
        )
        _validate_receiver_preflight(rows, preflight)
    if (
        manifest["execution_complete"]
        and not complete["request_audit"]["operationally_complete"]
    ):
        raise ValueError("Completed release contains incomplete request accounting")
    for key in keys:
        if (
            key.source_edition != manifest["source_snapshot"]
            or key.scope != "declared_swedish_register"
        ):
            raise ValueError(
                "National plan key names a foreign source edition or scope"
            )
        site = key.entity_id.split("/", 1)[0].removeprefix("neotoma:site:")
        if manifest["site_owners"].get(site) != key.native_owner_sha256:
            raise ValueError("National plan key differs from its declared native owner")
    _validate_site_dispositions(manifest, rows)
    sites = []
    expected_shards = complete.get("expected_shards")
    if not isinstance(expected_shards, list) or not expected_shards:
        raise ValueError("National release requires a nonempty shard declaration")
    shard_names = {
        f"shards/shard-{index}.json" for index in range(len(expected_shards))
    }
    if {name for name in pins if name.startswith("shards/")} != shard_names:
        raise ValueError("National release shard file population differs")
    actual_shards = [
        decode_neotoma_source(
            read_regular_file(output / name, max_bytes=64 * 1024 * 1024)
        )
        for name in sorted(shard_names)
    ]

    def receipt(row: dict[str, Any]) -> ShardReceipt:
        if (
            not isinstance(row, dict)
            or set(row) != {"shard_id", "plan_sha256", "request_ids"}
            or not isinstance(row["request_ids"], list)
        ):
            raise ValueError("National shard receipt fields are invalid")
        return ShardReceipt(
            row["shard_id"], row["plan_sha256"], tuple(row["request_ids"])
        )

    reconstructed = declared_shards(keys, shard_count=len(expected_shards))
    if tuple(receipt(row) for row in expected_shards) != reconstructed:
        raise ValueError(
            "National shard declaration differs from reconstructed requests"
        )
    if not shards_match(
        reconstructed,
        tuple(receipt(row) for row in actual_shards),
    ):
        raise ValueError(
            "National release shard receipts differ from the independent declaration"
        )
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
        "shard_receipts_verified": True,
        "scientific_admission": False,
        "execution_complete": manifest["execution_complete"],
        "not_attempted_sites": manifest["not_attempted_sites"],
        "failed_sites": manifest["failed_sites"],
        "declared_site_count": len(manifest["declared_native_sites"]),
    }


def main(argv: list[str] | None = None) -> int:
    """Verify an issued private release against its trusted manifest digest."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Verify a retained private national execution artifact"
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--trusted-manifest-sha256", required=True)
    parser.add_argument("--allow-incomplete", action="store_true")
    args = parser.parse_args(argv)
    print(
        native_json_text(
            read_release(
                args.output,
                trusted_manifest_sha256=args.trusted_manifest_sha256,
                require_complete=not args.allow_incomplete,
            )
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
