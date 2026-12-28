"""Publish and independently reopen a private declared cereal witness census."""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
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

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from . import checking, requests, source
from .checking import Checker, check_source_request
from .requests import (
    AGE_UNIT,
    PLAN,
    PLAN_SHA256,
    POLICY,
    canonical,
    decode,
    declared_plan,
)
from .source import WithheldProfile, acquire

_FORMAL = (
    Path("formal/Pollenomics/Data/CerealWindowWitness/Scoped.lean"),
    Path("formal/Pollenomics/Commands/Data/CerealWindowWitness/Scoped.lean"),
)
_PACKAGE = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/neotoma/scoped_cereal_window"
)
_SCHEMA = "swedish-scoped-cereal-window-witness.v1"
_MAX_BYTES = 16 * 1024 * 1024


def evaluate(repository: Path, authority: Path, checker: Checker) -> dict[str, Any]:
    """Obtain requests, native source authority and actual compiled verdicts."""
    checker.check_identity()
    plan = declared_plan(repository)
    profiles = acquire(repository, authority, plan)
    rows: list[dict[str, Any]] = []
    for item in plan:
        profile = profiles[item.owner.dataset]
        row = {
            "declaration": asdict(item),
            "authority": None
            if isinstance(profile, WithheldProfile)
            else profile.authority,
        }
        if isinstance(profile, WithheldProfile):
            row["evaluation"] = {
                "id": item.name,
                "status": profile.reason,
                "registered_samples": profile.registered_samples,
            }
        else:
            row["evaluation"] = check_source_request(checker, item, profile)
        rows.append(row)
    expected = {request.name for request in plan}
    observed = {row["evaluation"]["id"] for row in rows}
    if observed != expected or len(rows) != len(expected):
        raise ValueError(
            "Checked and withheld outcomes do not reconcile to the declared census"
        )
    by_status = Counter(row["evaluation"]["status"] for row in rows)
    return {
        "schema_version": _SCHEMA,
        "status_counts": dict(sorted(by_status.items())),
        "declared_requests": len(expected),
        "checked_requests": by_status["accepted"] + by_status["no_pair_in_roster"],
        "withheld_requests": by_status["empty_positive_roster"]
        + by_status["joint_source_use_refused"],
        "scope": {
            "window_unit": AGE_UNIT,
            "taxon_policy": POLICY,
            "intervals": "half-open source point ages",
            "authority": "private source-specific native use with attribution",
            "interpretation": "literal reported pollen counts on the declared conditional source chronologies",
        },
        "results": rows,
    }


def _capture_owners(repository: Path) -> dict[str, str]:
    owners = {}
    for module in (checking, requests, source):
        actual = Path(str(module.__file__)).resolve(strict=True)
        if actual.parent != repository / _PACKAGE:
            raise ValueError(
                "The loaded cereal witness module belongs to a different source checkout"
            )
        owners[actual.relative_to(repository).as_posix()] = sha256(
            read_regular_file(actual, max_bytes=512 * 1024)
        ).hexdigest()
    main = Path(__file__).resolve(strict=True)
    if main != repository / _PACKAGE / "delivery.py":
        raise ValueError(
            "The running cereal witness producer belongs to a different source checkout"
        )
    for relative in (*_FORMAL, main.relative_to(repository)):
        owners[relative.as_posix()] = sha256(
            read_regular_file(repository / relative, max_bytes=512 * 1024)
        ).hexdigest()
    return owners


def _expected(
    repository: Path, authority: Path, checker: Checker
) -> tuple[bytes, bytes]:
    before = _capture_owners(repository)
    report = evaluate(repository, authority, checker)
    assembled = canonical(report) + b"\n"
    if _capture_owners(repository) != before:
        raise ValueError("The cereal witness owner sources changed during evaluation")
    manifest = {
        "schema_version": _SCHEMA,
        "declared_request_path": PLAN.as_posix(),
        "declared_request_sha256": PLAN_SHA256,
        "checker_sha256": checker.expected_sha256,
        "executing_source_sha256": before,
        "members": {"witnesses.json": sha256(assembled).hexdigest()},
    }
    return assembled, canonical(manifest) + b"\n"


def publish(repository: Path, authority: Path, checker: Checker, output: Path) -> str:
    """Publish a complete private witness census under an absent artifact path."""
    repository = repository.resolve(strict=True)
    target = require_absent_artifact_output(repository, output)
    report, manifest = _expected(repository, authority, checker)
    target.parent.mkdir(parents=True, exist_ok=True)
    staged = target.with_name("." + target.name + ".pending-" + secrets.token_hex(8))
    with DirectoryAnchor(target.parent) as parent:
        with OwnedTreeWriter(
            staged,
            max_files=2,
            max_bytes=_MAX_BYTES,
            private=True,
            expected_parent=parent.identity[:2],
        ) as writer:
            writer.write_bytes("witnesses.json", report)
            writer.write_bytes("manifest.json", manifest)
            writer.validate_publication_attachment(staged)
            parent.check()
            publish_new_output_tree(
                final_output_root=target, staging_output_root=staged
            )
            writer.validate_publication_attachment(target)
    return sha256(manifest).hexdigest()


def verify(
    repository: Path,
    authority: Path,
    checker: Checker,
    output: Path,
    trusted_manifest_sha256: str,
) -> dict[str, Any]:
    """Reacquire source authority and compare every exact witness and withheld row."""
    root = repository.resolve(strict=True)
    directory = output.absolute()
    if (
        not directory.is_relative_to(root / "artifacts")
        or directory.resolve(strict=True) != directory
        or {path.name for path in directory.iterdir()}
        != {"manifest.json", "witnesses.json"}
    ):
        raise ValueError(
            "A private cereal witness bundle requires exactly two ordinary members"
        )
    manifest = read_regular_file(directory / "manifest.json", max_bytes=_MAX_BYTES)
    report = read_regular_file(directory / "witnesses.json", max_bytes=_MAX_BYTES)
    if sha256(manifest).hexdigest() != trusted_manifest_sha256:
        raise ValueError(
            "The cereal witness manifest differs from its independently recorded digest"
        )
    declared = decode(manifest)
    if not isinstance(declared, dict) or declared.get("members") != {
        "witnesses.json": sha256(report).hexdigest()
    }:
        raise ValueError(
            "Private cereal witness contents differ from the issued manifest"
        )
    if (report, manifest) != _expected(root, authority, checker):
        raise ValueError(
            "The cereal witness bundle differs from the guarded source replay"
        )
    decoded: dict[str, Any] = decode(report)
    return decoded


def main(argv: list[str] | None = None) -> int:
    """Publish or verify the bounded private result through the compiled checker."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--authority", required=True, type=Path)
    parser.add_argument("--checker", required=True, type=Path)
    parser.add_argument("--checker-sha256", required=True)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--output", type=Path)
    modes.add_argument("--verify", type=Path)
    parser.add_argument("--manifest-sha256")
    args = parser.parse_args(argv)
    checker = Checker(args.checker, args.checker_sha256)
    if args.output is not None:
        if args.manifest_sha256 is not None:
            parser.error("--manifest-sha256 requires --verify")
        digest = publish(args.repository, args.authority, checker, args.output)
        print(json.dumps({"manifest_sha256": digest}))
    else:
        if args.manifest_sha256 is None:
            parser.error("--verify requires --manifest-sha256")
        report = verify(
            args.repository, args.authority, checker, args.verify, args.manifest_sha256
        )
        print(
            json.dumps(
                {
                    "manifest_sha256": args.manifest_sha256,
                    "declared_requests": report["declared_requests"],
                    "status_counts": report["status_counts"],
                }
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
