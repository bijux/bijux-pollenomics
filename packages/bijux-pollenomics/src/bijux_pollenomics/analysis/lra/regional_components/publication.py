"""Atomic publication for authenticated, explicitly non-aggregated components."""

from __future__ import annotations

from contextlib import ExitStack, closing
import errno
import hashlib
from importlib import metadata
import json
from pathlib import Path
import secrets
import sys

from ....core.filesystem import BoundedInputTree, DirectoryAnchor, OwnedTreeWriter
from ....core.filesystem.owned_writes import _rename_noreplace
from ..engine.errors import LRARefusal
from ..outputs.reading import read_lra_product
from ..ownership import canonical_root, roots_overlap
from .contracts import (
    ComponentStatus,
    ExecutionStatus,
    RegionalComponentPlan,
    RegionalComponentRecord,
    RegionalComponentSet,
)

_STATUSES: tuple[ComponentStatus, ...] = (
    "completed",
    "refused",
    "failed",
    "not_run",
    "unobserved",
)


def _canonical(value: object) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def bundle_producer_identity() -> dict[str, object]:
    """Bind the component producer and its selected filesystem custody owners."""
    package = Path(__file__).parent
    paths = [
        package / name
        for name in (
            "__init__.py",
            "contracts.py",
            "publication.py",
            "reading.py",
            "workflow.py",
        )
    ]
    paths.append(package.parent / "api.py")
    paths.append(package.parent / "ownership.py")
    files = {
        path.relative_to(package.parent).as_posix(): _sha256(path.read_bytes())
        for path in paths
    }
    filesystem = package.parent.parent.parent / "core" / "filesystem"
    for name in ("anchors.py", "namespaces.py", "owned_writes.py", "regular_inputs.py"):
        files[f"core/filesystem/{name}"] = _sha256((filesystem / name).read_bytes())
    return {"host_version": metadata.version("bijux-pollenomics"), "files": files}


def _execution_status(records: tuple[RegionalComponentRecord, ...]) -> ExecutionStatus:
    completed = sum(record.item_status == "completed" for record in records)
    if completed == len(records):
        return "complete"
    if completed == 0 and all(record.item_status == "refused" for record in records):
        return "refused"
    return "partial"


def publish_regional_component_set(
    plan: RegionalComponentPlan,
    records: tuple[RegionalComponentRecord, ...],
    *,
    batch_sha256: str,
    batch_summary_bytes: bytes,
    grouping_evidence_source: Path,
    component_sources: dict[int, Path],
    request_bytes: dict[int, bytes],
    destination: Path,
) -> RegionalComponentSet:
    """Publish exact component outcomes without calculating an aggregate."""
    status = _execution_status(records)
    producer_identity = bundle_producer_identity()
    counts: dict[str, int] = {
        item_status: sum(record.item_status == item_status for record in records)
        for item_status in _STATUSES
    }
    destination = canonical_root(destination)
    source_paths = [canonical_root(grouping_evidence_source)]
    source_paths.extend(canonical_root(path) for path in component_sources.values())
    if any(roots_overlap(destination, source) for source in source_paths):
        raise ValueError("Regional component destination overlaps source evidence")
    with ExitStack() as stack:
        grouping = stack.enter_context(
            BoundedInputTree(
                grouping_evidence_source.parent,
                max_bytes=sys.maxsize,
                max_files=1,
                selected=grouping_evidence_source.name,
            )
        )
        children = {
            index: stack.enter_context(
                BoundedInputTree(path, max_bytes=sys.maxsize, max_files=sys.maxsize)
            )
            for index, path in component_sources.items()
        }
        grouping_bytes = grouping.read(grouping_evidence_source)
        if _sha256(grouping_bytes) != plan.grouping_evidence_sha256:
            raise ValueError("Grouping evidence changed before publication")
        if _sha256(batch_summary_bytes) != plan.batch_summary_sha256:
            raise ValueError("Batch summary changed before publication")
        plan_bytes = _canonical(plan.as_dict())
        component_bytes = b"".join(_canonical(record.as_dict()) for record in records)
        scientific_identity = {
            "plan": plan.as_dict(),
            "batch_sha256": batch_sha256,
            "components": [record.scientific_identity() for record in records],
            "component_execution_status": status,
            "counts": counts,
            "aggregation_performed": False,
            "aggregation_profile": None,
            "regional_estimate": None,
            "regional_uncertainty": None,
            "publication_profile": None,
            "scientific_acceptance": "not_evaluated",
            "bundle_producer_identity": producer_identity,
        }
        scientific_digest = _sha256(_canonical(scientific_identity))
        declared: dict[str, int] = {
            "evidence/grouping.bin": len(grouping_bytes),
            "evidence/batch-summary.json": len(batch_summary_bytes),
            "plan.json": len(plan_bytes),
            "components.jsonl": len(component_bytes),
        }
        for index, encoded_request in sorted(request_bytes.items()):
            declared[f"requests/{index:06d}.json"] = len(encoded_request)
        selected: list[tuple[RegionalComponentRecord, BoundedInputTree]] = []
        copied_paths: set[str] = set()
        directory_count = 4
        for record in records:
            if record.item_status != "completed":
                continue
            tree = children.get(record.index)
            if tree is None or record.product_path is None:
                raise ValueError("Completed component source is unavailable")
            OwnedTreeWriter._parts(record.product_path)
            if record.product_path in copied_paths:
                raise ValueError("Component product paths must be unique")
            copied_paths.add(record.product_path)
            selected.append((record, tree))
            directory_count += len(tree.directories) + 1
            for relative, stamp in tree.files.items():
                target = f"{record.product_path}/{relative}"
                OwnedTreeWriter._parts(target)
                if target in declared:
                    raise ValueError("Regional component output paths must be unique")
                declared[target] = stamp[4]
        inventory = dict.fromkeys(declared, "0" * 64)
        manifest = {
            "schema_version": "regional-component-set.v1",
            "product_kind": "regional_site_component_set",
            "component_execution_status": status,
            "counts": counts,
            "requested_component_count": len(records),
            "aggregation_performed": False,
            "aggregation_profile": None,
            "regional_estimate": None,
            "regional_uncertainty": None,
            "publication_profile": None,
            "scientific_acceptance": "not_evaluated",
            "scientific_content_sha256": scientific_digest,
            "bundle_producer_identity": scientific_identity["bundle_producer_identity"],
            "scientific_identity": scientific_identity,
            "files": inventory,
        }
        # Hash spellings have fixed length, so this is the exact final manifest
        # byte count. The data budget comes from closed inputs and declarations.
        manifest_size = len(_canonical(manifest))
        max_bytes = sum(declared.values()) + manifest_size
        max_files = max(len(declared) + 1, directory_count)
        parent = stack.enter_context(
            DirectoryAnchor(
                destination.parent,
                create=True,
                excluded=tuple(tree.anchor for tree in children.values()),
            )
        )
        stage = parent.path / f".{destination.name}.pending-{secrets.token_hex(16)}"
        writer = stack.enter_context(
            OwnedTreeWriter(
                stage,
                max_bytes=max_bytes,
                max_files=max_files,
                private=True,
                expected_parent=(parent.identity[0], parent.identity[1]),
            )
        )

        def write(name: str, content: bytes) -> None:
            if declared.get(name) != len(content):
                raise ValueError("Regional component declaration changed")
            writer.write_bytes(name, content)
            inventory[name] = _sha256(content)

        write("evidence/grouping.bin", grouping_bytes)
        write("evidence/batch-summary.json", batch_summary_bytes)
        writer.ensure_directory("requests")
        for index, encoded_request in sorted(request_bytes.items()):
            write(f"requests/{index:06d}.json", encoded_request)
        for record, tree in selected:
            product_path = record.product_path
            if product_path is None:
                raise ValueError("Completed component source is unavailable")
            writer.ensure_directory(product_path)
            for relative in sorted(tree.directories):
                if relative:
                    writer.ensure_directory(f"{product_path}/{relative}")
            for relative in sorted(tree.files):
                target = f"{product_path}/{relative}"
                with closing(tree.iter_chunks(tree.root / relative)) as chunks:
                    digest, size = writer.write_chunks(target, chunks)
                if size != declared[target]:
                    raise ValueError("Regional component input size changed")
                inventory[target] = digest
            reopened = read_lra_product(
                stage / product_path,
                expected_manifest_sha256=record.product_manifest_sha256,
            )
            if (
                reopened.product.scientific_content_sha256
                != record.product_scientific_content_sha256
            ):
                raise ValueError("Copied component scientific identity changed")
        write("plan.json", plan_bytes)
        write("components.jsonl", component_bytes)
        if bundle_producer_identity() != producer_identity:
            raise ValueError("Regional component producer changed during publication")
        encoded = _canonical(manifest)
        if len(encoded) != manifest_size:
            raise ValueError("Regional component manifest budget changed")
        writer.write_bytes("manifest.json", encoded)
        grouping.validate()
        for tree in children.values():
            tree.validate()
        parent.check()
        writer.validate_closed_attachment(stage)
        try:
            _rename_noreplace(parent.fd, stage.name, destination.name)
        except FileExistsError as exc:
            raise LRARefusal("lra_output_exists", str(destination)) from exc
        except OSError as exc:
            if exc.errno == errno.ENOTSUP:
                raise LRARefusal(
                    "atomic_publication_unavailable", str(destination)
                ) from exc
            raise
        parent.check()
        grouping.anchor.check()
        for tree in children.values():
            tree.anchor.check()
        writer.validate_closed_attachment(destination)
        return RegionalComponentSet(
            destination, _sha256(encoded), scientific_digest, status, counts
        )
