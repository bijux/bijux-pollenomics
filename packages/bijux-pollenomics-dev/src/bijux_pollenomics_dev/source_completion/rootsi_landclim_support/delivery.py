"""Publish and verify the source-bound Rootsi candidate support certificate."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import secrets
import subprocess
from typing import Any

from bijux_pollenomics.core.filesystem import (
    BoundedInputTree,
    DirectoryAnchor,
    OwnedTreeWriter,
    read_regular_file,
)
from bijux_pollenomics.core.owned_tree import publish_new_output_tree
from bijux_pollenomics.evidence.source_custody import checked_directory

from ...ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ...landscape_history.landclim.turnover import calculation_pins
from .. import rootsi_landclim_overlap
from . import source

_MAX_BYTES = 4 * 1024**2
_MEMBERS = ("manifest.json", "support.json", "request.json")


def _json(value: dict[str, Any]) -> bytes:
    return (
        json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n"
    ).encode()


def _code(repository: Path) -> dict[str, str]:
    files = (
        Path(__file__),
        Path(str(source.__file__)),
        Path(str(rootsi_landclim_overlap.__file__)),
    )
    package = repository / "packages/bijux-pollenomics-dev/src"
    if any(
        not file.is_relative_to(package) or file.resolve(strict=True) != file
        for file in files
    ):
        raise ValueError(
            "Rootsi support producer does not belong to the selected checkout"
        )
    return calculation_pins(repository) | {
        file.relative_to(repository).as_posix(): sha256(
            read_regular_file(file, max_bytes=512 * 1024)
        ).hexdigest()
        for file in files
    }


def _checker_digest(executable: Path) -> str:
    return sha256(read_regular_file(executable, max_bytes=128 * 1024**2)).hexdigest()


def _replay(repository: Path, checker: Path, checker_sha256: str) -> dict[str, bytes]:
    executable = checker.absolute()
    if (
        executable.resolve(strict=True) != executable
        or _checker_digest(executable) != checker_sha256
    ):
        raise ValueError(
            "Rootsi support checker differs from its exact executable identity"
        )
    code = _code(repository)
    account, request = source.build(repository)
    witness = _json(request)
    run = subprocess.run(
        [str(executable)], input=witness, capture_output=True, timeout=30, check=False
    )
    if _checker_digest(executable) != checker_sha256 or _code(repository) != code:
        raise ValueError("Rootsi support checker or producer changed during replay")
    if (run.returncode, run.stdout, run.stderr) != (
        0,
        b"rootsi-landclim-support-accepted\n",
        b"",
    ):
        raise ValueError(
            "Compiled Rootsi support checker refused the represented population"
        )
    account["formal_scope"] = (
        "The governed checker verifies the finite roster, conditional forced count and singleton model. "
        "The producer and reader reconcile actual input ownership, and the checker does not authenticate it."
    )
    report = _json(account)
    return {
        "manifest.json": _json(
            {
                "schema_version": source.SCHEMA,
                "checker_sha256": checker_sha256,
                "executing_source_sha256": code,
                "members": {
                    "support.json": sha256(report).hexdigest(),
                    "request.json": sha256(witness).hexdigest(),
                },
            }
        ),
        "support.json": report,
        "request.json": witness,
    }


def publish(repository: Path, checker: Path, checker_sha256: str, output: Path) -> str:
    """Publish one complete certificate tree under the repository artifacts root."""
    root = checked_directory(repository.absolute())
    destination = require_absent_artifact_output(root, output)
    members = _replay(root, checker, checker_sha256)
    staging = destination.with_name(f".{destination.name}-{secrets.token_hex(8)}")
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
        for name, body in members.items():
            writer.write_bytes(name, body)
        writer.validate_publication_attachment(staging)
        parent.check()
        publish_new_output_tree(
            final_output_root=destination, staging_output_root=staging
        )
        writer.validate_publication_attachment(destination)
    return sha256(members["manifest.json"]).hexdigest()


def verify(
    repository: Path,
    checker: Path,
    checker_sha256: str,
    output: Path,
    trusted_manifest_sha256: str,
) -> dict[str, Any]:
    """Reacquire the exact source population and reproduce all certificate members."""
    root = checked_directory(repository.absolute())
    artifact = checked_directory(output.absolute())
    if not artifact.is_relative_to(root / "artifacts"):
        raise ValueError("Rootsi support evidence must be a repository artifact")
    with BoundedInputTree(
        artifact, max_files=len(_MEMBERS), max_bytes=_MAX_BYTES
    ) as tree:
        if set(tree.files) != set(_MEMBERS):
            raise ValueError(
                "Rootsi support evidence must contain exactly its three declared members"
            )
        members = {name: tree.read(tree.root / name) for name in _MEMBERS}
        tree.check()
    if sha256(members["manifest.json"]).hexdigest() != trusted_manifest_sha256:
        raise ValueError("Rootsi support manifest differs from its trusted digest")
    if members != _replay(root, checker, checker_sha256):
        raise ValueError("Rootsi support evidence differs from the exact source replay")
    result: dict[str, Any] = json.loads(members["support.json"])
    return result


def main(argv: list[str] | None = None) -> int:
    """Run the governed checker in source publication or trusted readback mode."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--checker", type=Path, required=True)
    parser.add_argument("--checker-sha256", required=True)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--output", type=Path)
    modes.add_argument("--verify", type=Path)
    parser.add_argument("--manifest-sha256")
    args = parser.parse_args(argv)
    if args.output is not None:
        if args.manifest_sha256 is not None:
            parser.error("--manifest-sha256 applies only to --verify")
        digest = publish(
            args.repository, args.checker, args.checker_sha256, args.output
        )
    else:
        if args.manifest_sha256 is None:
            parser.error("--verify requires --manifest-sha256")
        verify(
            args.repository,
            args.checker,
            args.checker_sha256,
            args.verify,
            args.manifest_sha256,
        )
        digest = args.manifest_sha256
    print(json.dumps({"manifest_sha256": digest}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
