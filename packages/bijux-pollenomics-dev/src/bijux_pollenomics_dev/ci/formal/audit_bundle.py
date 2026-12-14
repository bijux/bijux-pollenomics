"""Bind a small transferred audit workspace to a rechecked same-run build.

The workflow must require the build job to succeed and transfer this manifest
from that job in the same run. The manifest detects changes; it is not a
signature and does not authenticate the runner or artifact service.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from . import gate


def _run_identity() -> tuple[str, str]:
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=gate.ROOT,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()
    run = os.environ.get("GITHUB_RUN_ID", "")
    if (
        not re.fullmatch(r"[0-9a-f]{40}", head)
        or os.environ.get("GITHUB_SHA") != head
        or not run.isascii()
        or not run.isdecimal()
    ):
        raise ValueError("Audit bundle requires the exact workflow checkout and run")
    if subprocess.run(
        ["git", "status", "--porcelain=v1", "--untracked-files=all"],
        cwd=gate.ROOT,
        text=True,
        capture_output=True,
        check=True,
    ).stdout:
        raise ValueError("Audit bundle checkout is dirty")
    return head, run


def _subset(build: Path) -> dict[str, str]:
    library = build / ".lake/build/lib/lean"
    checker = build / ".lake/build/bin/pairing-checker"
    if checker.is_symlink() or not checker.is_file() or checker.stat().st_nlink != 1:
        raise ValueError("Audit pairing checker is missing or linked")
    return {
        "lean_library": gate._tree_digest(library),
        "pairing_checker": gate._digest_file(checker),
    }


def create_manifest(formal: Path, build: Path, *, head: str, run: str) -> bytes:
    """Capture audit inputs only after verifying the complete rechecked build."""
    gate.validate_build_receipt(formal, build)
    receipt = gate._receipt_path(build, ".formal-gate-build.json")
    payload = {
        "schema_version": "formal-audit-subset.v1",
        "head": head,
        "run": run,
        "build_receipt_sha256": gate._digest_file(receipt),
        "inputs": _subset(build),
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def validate_subset(
    formal: Path, build: Path, manifest: bytes, *, head: str, run: str
) -> None:
    """Validate transferred audit inputs against their full-build manifest."""
    if type(manifest) is not bytes or len(manifest) > 65536:
        raise ValueError("Audit subset manifest is invalid or too large")

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Audit subset manifest has duplicate fields")
            result[key] = value
        return result

    try:
        payload = json.loads(manifest, object_pairs_hook=unique)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Audit subset manifest is malformed") from error
    receipt = gate._receipt_path(build, ".formal-gate-build.json")
    if payload != {
        "schema_version": "formal-audit-subset.v1",
        "head": head,
        "run": run,
        "build_receipt_sha256": gate._digest_file(receipt),
        "inputs": _subset(build),
    }:
        raise ValueError("Audit subset identity or inputs differ")
    gate._validate_lake_tree(build)
    root = build / ".lake/build"
    for path in root.rglob("*"):
        if (
            path.is_file()
            and path.relative_to(root).as_posix() != "bin/pairing-checker"
            and not path.is_relative_to(root / "lib/lean")
        ):
            raise ValueError("Audit subset contains an unexpected build file")
    try:
        original = json.loads(receipt.read_bytes(), object_pairs_hook=unique)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Full build receipt is invalid") from error
    current = gate._receipt(formal, build)
    if type(original) is not dict or set(original) != set(current):
        raise ValueError("Full build receipt has an invalid structure")
    # The full-tree digest is attested by the build job, while the manifest
    # separately binds the exact objects and checker consumed by this audit.
    current["build"] = original["build"]
    if current != original:
        raise ValueError("Audit subset source or toolchain differs from the build")


def main() -> None:
    """Create an audit subset manifest for this exact workflow run."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    build = gate._owned_root(args.build_root)
    head, run = _run_identity()
    data = create_manifest(gate.ROOT / "formal", build, head=head, run=run)
    with args.manifest.open("xb") as stream:
        stream.write(data)


if __name__ == "__main__":
    main()
