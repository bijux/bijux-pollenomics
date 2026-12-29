"""Publish or reopen private Swedish common-panel sensitivity evidence."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import secrets
from typing import Any

from bijux_pollenomics.core.filesystem import (
    DirectoryAnchor,
    OwnedTreeWriter,
    read_regular_file,
)
from bijux_pollenomics.core.owned_tree import publish_new_output_tree
from bijux_pollenomics.evidence.source_custody import checked_directory

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ... import swedish_direct_pollen
from ..swedish_frozen_evaluation import sources
from . import count_transfer, qualified_account, sensitivity, source_account
from .qualified_account import SCHEMA, evaluate

_MEMBERS = ("manifest.json", "sensitivity.json")
_MAX_BYTES = 4 * 1024**2
_MODULES = (
    count_transfer,
    qualified_account,
    sensitivity,
    source_account,
    sources,
    swedish_direct_pollen,
)


def _json(value: dict[str, Any]) -> bytes:
    return (
        json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n"
    ).encode()


def _code(repository: Path) -> dict[str, str]:
    paths = [Path(str(module.__file__)) for module in _MODULES] + [Path(__file__)]
    package = repository / "packages/bijux-pollenomics-dev/src"
    if any(
        not path.is_relative_to(package) or path.resolve(strict=True) != path
        for path in paths
    ):
        raise ValueError("Swedish panel producer code belongs to another checkout")
    return {
        path.relative_to(repository).as_posix(): sha256(
            read_regular_file(path, max_bytes=512 * 1024)
        ).hexdigest()
        for path in paths
    }


def _replay(
    repository: Path, authority: sources.AuthorityInputs
) -> tuple[bytes, bytes]:
    code = _code(repository)
    report = _json(evaluate(repository, authority))
    if _code(repository) != code:
        raise ValueError("Swedish panel producer sources changed during replay")
    manifest = _json(
        {
            "schema_version": SCHEMA,
            "executing_source_sha256": code,
            "members": {"sensitivity.json": sha256(report).hexdigest()},
        }
    )
    return manifest, report


def publish(repository: Path, authority: sources.AuthorityInputs, output: Path) -> str:
    """Write a closed private result tree under an absent artifact path."""
    root = checked_directory(repository.absolute())
    destination = require_absent_artifact_output(root, output)
    manifest, report = _replay(root, authority)
    staging = destination.with_name("." + destination.name + "-" + secrets.token_hex(8))
    with (
        DirectoryAnchor(destination.parent) as parent,
        OwnedTreeWriter(
            staging,
            max_files=len(_MEMBERS),
            max_bytes=_MAX_BYTES,
            private=True,
            expected_parent=parent.identity[:2],
        ) as writer,
    ):
        for name, body in zip(_MEMBERS, (manifest, report), strict=True):
            writer.write_bytes(name, body)
        writer.validate_publication_attachment(staging)
        parent.check()
        publish_new_output_tree(
            final_output_root=destination, staging_output_root=staging
        )
        writer.validate_publication_attachment(destination)
    return sha256(manifest).hexdigest()


def verify(
    repository: Path,
    authority: sources.AuthorityInputs,
    output: Path,
    trusted_manifest_sha256: str,
) -> dict[str, Any]:
    """Reacquire source authority and match every result and certificate member."""
    root = checked_directory(repository.absolute())
    destination = checked_directory(output.absolute())
    if not destination.is_relative_to(root / "artifacts") or {
        member.name for member in destination.iterdir()
    } != set(_MEMBERS):
        raise ValueError("Swedish panel evidence must be a closed repository artifact")
    manifest, report = (
        read_regular_file(destination / member, max_bytes=_MAX_BYTES)
        for member in _MEMBERS
    )
    if sha256(manifest).hexdigest() != trusted_manifest_sha256:
        raise ValueError("Swedish panel manifest differs from its trusted digest")
    if (manifest, report) != _replay(root, authority):
        raise ValueError("Swedish panel evidence differs from the exact native replay")
    result: dict[str, Any] = json.loads(report)
    return result


def main(argv: list[str] | None = None) -> int:
    """Select a confined publication or readback using the recorded source inputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    for name in ("policy", "capture", "responses", "doi-records"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument("--output", type=Path)
    operation.add_argument("--verify", type=Path)
    parser.add_argument("--manifest-sha256")
    args = parser.parse_args(argv)
    authority = sources.AuthorityInputs(
        args.policy, args.capture, args.responses, args.doi_records
    )
    if args.output is not None:
        if args.manifest_sha256 is not None:
            parser.error("--manifest-sha256 applies to --verify")
        digest = publish(args.repository, authority, args.output)
    else:
        if args.manifest_sha256 is None:
            parser.error("--verify requires --manifest-sha256")
        digest = args.manifest_sha256
        verify(args.repository, authority, args.verify, digest)
    print(json.dumps({"manifest_sha256": digest}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
