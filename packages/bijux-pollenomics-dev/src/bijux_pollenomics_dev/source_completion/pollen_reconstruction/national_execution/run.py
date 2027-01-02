"""Run the frozen native source frame with guarded reuse and explicit science limits."""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from hashlib import sha256
from importlib import import_module
from pathlib import Path, PurePosixPath
import resource
import sys
import time
from typing import Any

from bijux_pollenomics.analysis.lra.completeness.dependencies import (
    ProductDependency,
    ProductState,
    changed_products,
    dependency_states,
)
from bijux_pollenomics.analysis.lra.completeness.requests import partition_requests
from bijux_pollenomics.analysis.lra.completeness.shards import (
    ShardReceipt,
    declared_shards,
    shards_match,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ...swedish_source_use.neotoma_json import decode_neotoma_source, native_json_text
from .assessments import assess_requests
from .checkpoints import Checkpoint, read_checkpoint
from .execution import ObservationBatch, run_observed_batch
from .observed_workers import ObservedJob, ObservedProduct
from .planning import plan_requests
from .product_requests import depth_requests, receiver_preflight, scenario_requests
from .receiver_inventory import load_receiver_inventory
from .release_products import publish_release, read_release
from .scenarios import chronology_scenarios
from .source_preparation import (
    PreparedObservations,
    SourceSettings,
    prepare_observations,
)


def _owner_pins(repository: Path) -> tuple[tuple[str, str], ...]:
    prefix = "source_completion/pollen_reconstruction/national_execution/"
    owners = [
        (
            "bijux_pollenomics_dev",
            f"packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/{prefix}{name}.py",
        )
        for name in (
            "run",
            "assessments",
            "source_preparation",
            "native_reference",
            "planning",
            "product_requests",
            "receiver_geometry",
            "receiver_inventory",
            "observed_workers",
            "execution",
            "checkpoints",
            "scenarios",
            "release_products",
        )
    ]
    owners += [
        (
            "bijux_pollenomics",
            f"packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/completeness/{name}.py",
        )
        for name in ("requests", "audit", "shards", "dependencies")
    ]
    result = {}
    for package, relative in owners:
        module_name = (
            relative.split(f"/src/{package}/", 1)[1]
            .removesuffix(".py")
            .replace("/", ".")
        )
        module = import_module(package + "." + module_name)
        expected = (repository / relative).resolve(strict=True)
        if module.__file__ is None or Path(module.__file__).resolve() != expected:
            raise ValueError("National run owner belongs to another checkout")
        result[str(expected)] = sha256(
            read_regular_file(expected, max_bytes=4 * 1024 * 1024)
        ).hexdigest()
    for function, module_name, function_name in (
        (prepare_observations, "source_preparation", "prepare_observations"),
        (run_observed_batch, "execution", "run_observed_batch"),
        (chronology_scenarios, "scenarios", "chronology_scenarios"),
        (receiver_preflight, "product_requests", "receiver_preflight"),
        (load_receiver_inventory, "receiver_inventory", "load_receiver_inventory"),
        (assess_requests, "assessments", "assess_requests"),
        (read_checkpoint, "checkpoints", "read_checkpoint"),
        (publish_release, "release_products", "publish_release"),
        (read_release, "release_products", "read_release"),
    ):
        module = import_module(
            "bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution."
            + module_name
        )
        expected = (
            repository
            / f"packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/{prefix}{module_name}.py"
        )
        if function is not getattr(module, function_name) or Path(
            function.__code__.co_filename
        ).resolve() != expected.resolve(strict=True):
            raise ValueError("National run entry point has a foreign callable owner")
    return tuple(sorted(result.items()))


def _previous(path: Path | None, pin: str | None) -> dict[str, Any]:
    if path is None:
        if pin is not None:
            raise ValueError("A resume receipt pin requires its actual manifest")
        return {}
    if pin is None:
        raise ValueError("Resume requires an independently retained manifest pin")
    raw = read_regular_file(path, max_bytes=64 * 1024 * 1024)
    if sha256(raw).hexdigest() != pin:
        raise ValueError("Previous rerun manifest differs from its trusted pin")
    previous = decode_neotoma_source(raw)
    if previous.get("schema") != "swedish-national-rerun.v1":
        raise ValueError("Previous rerun manifest has an unsupported schema")
    if any(
        type(row.get("permitted")) is not bool
        for row in previous.get("product_states", [])
    ):
        raise ValueError("Previous product rights dispositions are not typed")
    return previous


def _resume(
    prepared: PreparedObservations, previous: dict[str, Any], root: Path | None
) -> tuple[dict[int, ObservedProduct], list[dict[str, Any]]]:
    cached = {}
    records = []
    references = previous.get("checkpoints", {})
    if not isinstance(references, dict):
        raise ValueError("Previous checkpoint roster is invalid")
    for job in prepared.jobs:
        row = references.get(str(job.site_id))
        status = "not_present"
        reason = None
        if row is not None:
            if root is None or not isinstance(row, dict):
                raise ValueError("Checkpoint source directory is unavailable")
            name = row.get("relative_directory")
            relative = PurePosixPath(name) if isinstance(name, str) else None
            if (
                relative is None
                or relative.is_absolute()
                or ".." in relative.parts
                or relative.as_posix() != name
            ):
                raise ValueError(
                    "Checkpoint directory is not a canonical relative path"
                )
            try:
                cached[job.site_id] = read_checkpoint(
                    Checkpoint(str(root / name), row["receipt_sha256"]), job
                )
                status = "reused_after_fresh_source_assessment"
            except (OSError, ValueError, KeyError, TypeError) as error:
                status = "stale_or_invalid_recompute"
                reason = f"{type(error).__name__}:{error}"
        records.append(
            {
                "site_id": job.site_id,
                "status": status,
                "reason": reason,
                "job_sha256": job.fingerprint,
            }
        )
    return cached, records


def _assemble_observed_batch(
    jobs: dict[int, ObservedJob],
    order: Sequence[int],
    cached: dict[int, ObservedProduct],
    *,
    max_workers: int,
    stop_after: int | None,
) -> tuple[ObservationBatch, ObservationBatch]:
    """Run pending work and assemble cached and fresh products in site order."""
    pending = tuple(jobs[site] for site in order if site not in cached)
    computed = run_observed_batch(
        pending, max_workers=max_workers, interrupt_after=stop_after
    )
    batch = ObservationBatch(
        tuple(sorted((*cached.values(), *computed.products), key=lambda p: p.site_id)),
        computed.failures,
        computed.not_attempted,
        computed.elapsed_seconds,
        computed.max_in_flight,
    )
    return batch, computed


def _states(prepared: PreparedObservations) -> tuple[ProductState, ...]:
    config = sha256(
        b"maintained_native_depth_defaults;no_model_configuration"
    ).hexdigest()
    permitted = set(
        decode_neotoma_source(prepared.authority_bytes).get("permitted", {})
    )
    nodes = []
    for job in prepared.jobs:
        dataset_ids = {
            f"neotoma:dataset:{dataset}"
            for site, _unit, dataset in prepared.frame.datasets
            if site == job.site_id
        }
        nodes.append(
            ProductDependency(
                f"native-observed:{job.site_id}",
                (
                    ("native-owner", job.native_owner_sha256),
                    ("prepared-counts", sha256(job.counts_bytes).hexdigest()),
                ),
                config,
                sha256(native_json_text(dict(job.producer_pins)).encode()).hexdigest(),
                job.effective_authority_sha256,
                bool(dataset_ids & permitted),
                figures=(f"sites/{job.site_id}/native-depth.svg",),
                claims=(f"source-observation-profile:{job.site_id}",),
            )
        )
    return dependency_states(nodes)


def build_run(
    repository: Path,
    output: Path,
    settings: SourceSettings,
    *,
    max_workers: int = 2,
    shard_count: int = 4,
    resume_manifest: Path | None = None,
    trusted_resume_sha256: str | None = None,
    verify_execution: bool = True,
    stop_after: int | None = None,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
    receiver_archive: Path | None = None,
    command: Sequence[str] = (),
) -> dict[str, Any]:
    """Prepare sources afresh before reading any cached numerical values.

    The supported national product is observed native-depth evidence. Regional
    and local scientific requests remain explicit non-admission records until
    qualified inputs, definitions, chronology and use decisions are supplied.
    No numerical LRA engine or alternative source-use bypass is implemented.
    """
    if (
        type(max_workers) is not int
        or max_workers < 1
        or type(shard_count) is not int
        or shard_count < 1
        or type(verify_execution) is not bool
    ):
        raise ValueError(
            "A positive worker budget and explicit verification flag are required"
        )
    root = repository.resolve(strict=True)
    if stop_after is not None and (type(stop_after) is not int or stop_after < 0):
        raise ValueError("Interruption boundary requires a nonnegative integer")
    destination = require_absent_artifact_output(
        root, output if output.is_absolute() else root / output
    )
    parent = destination.parent.stat(follow_symlinks=False)
    expected_parent = (parent.st_dev, parent.st_ino)
    owners = _owner_pins(root)
    start = time.monotonic()
    prepared = prepare_observations(
        root,
        settings,
        reviewer_records=tuple(reviewer_records),
        reviewer_context=dict(reviewer_context or {}),
        verify_reviewer=verify_reviewer,
    )
    preparation_seconds = time.monotonic() - start
    inventory = (
        None
        if receiver_archive is None
        else load_receiver_inventory(root, receiver_archive)
    )
    geometry = receiver_preflight(prepared.frame, inventory)
    scenarios = chronology_scenarios(prepared)
    planned = (
        *plan_requests(prepared.frame),
        *depth_requests(prepared.frame),
        *scenario_requests(prepared.frame, scenarios),
    )
    declarations = declared_shards(planned, shard_count=shard_count)
    previous = _previous(resume_manifest, trusted_resume_sha256)
    cached, cache_records = _resume(
        prepared, previous, resume_manifest.parent if resume_manifest else None
    )
    jobs = {job.site_id: job for job in prepared.jobs}
    depth_keys = {
        key.identity: int(key.entity_id.removeprefix("neotoma:site:"))
        for key in depth_requests(prepared.frame)
    }
    order = [
        depth_keys[key.identity]
        for partition in partition_requests(planned, shard_count=shard_count)
        for key in partition
        if key.identity in depth_keys
    ]
    batch, computed = _assemble_observed_batch(
        jobs, order, cached, max_workers=max_workers, stop_after=stop_after
    )
    complete = not batch.failures and not batch.not_attempted
    rows, completeness = assess_requests(prepared, scenarios, batch, geometry=geometry)
    if complete and not completeness["request_audit"]["operationally_complete"]:
        raise ValueError("National request populations do not reconcile")
    by_identity = {row["request_id"]: row for row in rows}
    actual = tuple(
        ShardReceipt(
            declared.shard_id,
            declared.plan_sha256,
            tuple(key for key in declared.request_ids if key in by_identity),
        )
        for declared in declarations
    )
    if not shards_match(declarations, actual):
        raise ValueError("National shard receipts do not reconcile")
    runtime = [
        {
            "mode": "fresh_source_preparation",
            "sites": len(jobs),
            "elapsed_seconds": preparation_seconds,
            "units": "wall_seconds",
            "parity": "not_a_numerical_comparison",
        },
        {
            "mode": "national_batch",
            "sites": len(jobs),
            "computed_sites": len(computed.products),
            "reused_sites": len(cached),
            "elapsed_seconds": computed.elapsed_seconds,
            "units": "wall_seconds",
            "parity": "reference" if complete else "interrupted_incomplete",
        },
    ]
    parity = []
    if verify_execution and complete:
        summaries = {
            product.site_id: decode_neotoma_source(product.summary_bytes)["site"]
            for product in batch.products
        }
        selected = {
            min(jobs),
            max(jobs),
            max(summaries, key=lambda site: summaries[site]["sample_count"]),
        }
        for band in {row["latitude_band"] for row in summaries.values()}:
            selected.add(
                min(
                    site
                    for site, row in summaries.items()
                    if row["latitude_band"] == band
                )
            )
        for country in {
            value for row in summaries.values() for value in row["country_codes"]
        }:
            selected.add(
                min(
                    site
                    for site, row in summaries.items()
                    if country in row["country_codes"]
                )
            )
        indexed = {product.site_id: product for product in batch.products}
        for site in sorted(selected):
            single = run_observed_batch((jobs[site],), max_workers=1)
            matched = not single.failures and single.products == (indexed[site],)
            if not matched:
                raise ValueError("Independent fresh-process site replay differs")
            parity.append(
                {
                    "site_id": site,
                    "exact_peer_parity": True,
                    "product_sha256": indexed[site].identity,
                }
            )
            runtime.append(
                {
                    "mode": "fresh_process_single_site",
                    "site_id": site,
                    "sites": 1,
                    "elapsed_seconds": single.elapsed_seconds,
                    "units": "wall_seconds",
                    "parity": "exact_bytes",
                }
            )
        reordered = run_observed_batch(
            tuple(jobs[site] for site in reversed(order)),
            max_workers=max(1, max_workers - 1),
        )
        if reordered.failures or reordered.products != batch.products:
            raise ValueError("Reordered national worker products differ")
        runtime.append(
            {
                "mode": "reverse_order_changed_worker_boundary",
                "sites": len(jobs),
                "elapsed_seconds": reordered.elapsed_seconds,
                "units": "wall_seconds",
                "parity": "exact_bytes",
            }
        )
    prepared.assert_unchanged()
    if _owner_pins(root) != owners:
        raise ValueError("National orchestration owner changed during execution")
    current_states = _states(prepared)
    old_states = tuple(
        ProductState(
            row["product_id"],
            row["fingerprint"],
            row["permitted"],
            tuple(row["figures"]),
            tuple(row["claims"]),
        )
        for row in previous.get("product_states", [])
    )
    rerun = {
        "schema": "swedish-national-rerun.v1",
        "register_sha256": prepared.frame.register_sha256,
        "source_snapshot": prepared.frame.source_snapshot,
        "product_states": [asdict(row) for row in current_states],
        "affected_results": changed_products(old_states, current_states),
        "cache_decisions": cache_records,
        "fresh_source_assessment_before_cache": True,
        "worker_budget": max_workers,
        "shard_count": shard_count,
        "declared_shards": [asdict(row) for row in declarations],
        "returned_shards": [asdict(row) for row in actual],
        "numerical_model_engine": "not_invoked;no_qualified_native_regional_or_local_fit_request",
        "KK10_scope": "No comparison/source-mask request was admitted; independent pollen outputs have no KK10 parent.",
        "regional_donor_scope": "No regional model was fitted or used as a local donor; synthetic dependency controls are separate evidence.",
        "product_state_scope": "planned_effective_dependencies;completion_requires_authenticated_site_checkpoints",
    }
    completeness.update(
        {
            "source_preparation_seconds": preparation_seconds,
            "fresh_process_single_parity": parity,
            "parity_requested": verify_execution,
            "parity_run": verify_execution and complete,
            "shards_match": True,
            "expected_shards": [asdict(row) for row in declarations],
            "peak_parent_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "rss_units": "bytes_on_darwin_kib_on_linux",
            "platform": sys.platform,
            "fitted_model_compute_estimate": {
                "admitted_fits": 0,
                "seconds": 0,
                "scope": "zero admitted fits;not a fitted-model unit-cost forecast",
            },
        }
    )
    rerun["owner_sha256"] = dict(owners)
    rerun["owner_scope"] = (
        "captured_loaded_owner_files_rechecked;not_an_executing_bytecode_or_human_approval_attestation"
    )
    result = publish_release(
        root,
        destination,
        prepared,
        batch,
        request_rows=rows,
        completeness=completeness,
        scenarios=scenarios,
        rerun_manifest=rerun,
        runtime_rows=runtime,
        command=command,
        expected_parent=expected_parent,
        complete=complete,
        receiver_inventory=inventory,
        record_receiver_preflight=True,
    )
    readback = read_release(
        destination,
        trusted_manifest_sha256=result["manifest_sha256"],
        require_complete=complete,
        repository=root if receiver_archive is not None else None,
        receiver_archive=receiver_archive,
    )
    return {
        "output": str(destination),
        "manifest_sha256": result["manifest_sha256"],
        "readback": readback,
        "scientific_admission": False,
        "execution_complete": complete,
    }


def main(argv: list[str] | None = None) -> int:
    """Execute a source-qualified run or record an honest interruption."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repository",
        "output",
        "raw-root",
        "normalized-root",
        "register",
        "retained-screen",
        "policy",
        "capture-receipt",
        "public-responses",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--register-sha256", required=True)
    parser.add_argument("--trusted-capture-sha256", required=True)
    parser.add_argument("--historical-records", type=Path)
    parser.add_argument("--receiver-archive", type=Path)
    parser.add_argument("--max-workers", type=int, default=2)
    parser.add_argument("--shard-count", type=int, default=4)
    parser.add_argument("--resume-manifest", type=Path)
    parser.add_argument("--trusted-resume-sha256")
    parser.add_argument("--skip-parity", action="store_true")
    parser.add_argument("--stop-after", type=int)
    args = parser.parse_args(argv)
    settings = SourceSettings(
        args.raw_root,
        args.normalized_root,
        args.register,
        args.register_sha256,
        args.retained_screen,
        args.policy,
        args.capture_receipt,
        args.trusted_capture_sha256,
        args.public_responses,
        args.historical_records,
    )
    result = build_run(
        args.repository,
        args.output,
        settings,
        max_workers=args.max_workers,
        shard_count=args.shard_count,
        resume_manifest=args.resume_manifest,
        trusted_resume_sha256=args.trusted_resume_sha256,
        verify_execution=not args.skip_parity,
        stop_after=args.stop_after,
        receiver_archive=args.receiver_archive,
        command=sys.argv if argv is None else argv,
    )
    print(native_json_text(result))
    return 0 if result["execution_complete"] else 130


if __name__ == "__main__":
    raise SystemExit(main())
