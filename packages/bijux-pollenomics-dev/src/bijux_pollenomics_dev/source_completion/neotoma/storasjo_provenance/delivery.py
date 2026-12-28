"""Produce or verify the private Storasjö source-version account."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import OwnedTreeWriter, read_regular_file

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ...swedish_source_use.neotoma_json import native_json_text
from .account import build_account
from .sources import read_sources

ACCOUNT = "source-provenance.json"
MAX_ACCOUNT_BYTES = 2_000_000


def _product(
    repository: Path,
    responses: Path,
    licence_root: Path,
    repeat_review: Path,
    registry_readback: Path,
) -> bytes:
    evidence = read_sources(
        repository, responses, licence_root, repeat_review, registry_readback
    )
    return (native_json_text(build_account(evidence)) + "\n").encode()


def publish(
    repository: Path,
    output: Path,
    responses: Path,
    licence_root: Path,
    repeat_review: Path,
    registry_readback: Path,
) -> dict[str, Any]:
    """Publish only the reviewed private account into a new artifacts directory."""
    repository = repository.resolve(strict=True)
    destination = require_absent_artifact_output(
        repository, output if output.is_absolute() else repository / output
    )
    parent = destination.parent.stat(follow_symlinks=False)
    raw = _product(
        repository, responses, licence_root, repeat_review, registry_readback
    )
    with OwnedTreeWriter(
        destination,
        max_bytes=MAX_ACCOUNT_BYTES,
        max_files=1,
        private=True,
        expected_parent=(parent.st_dev, parent.st_ino),
    ) as writer:
        writer.write_bytes(ACCOUNT, raw)
        writer.validate_publication_attachment(destination)
    return _receipt(raw)


def read_account(
    repository: Path,
    output: Path,
    responses: Path,
    licence_root: Path,
    repeat_review: Path,
    registry_readback: Path,
) -> dict[str, Any]:
    """Verify the account against the identified sources, including the legacy selection."""
    repository = repository.resolve(strict=True)
    expected = _product(
        repository, responses, licence_root, repeat_review, registry_readback
    )
    location = output if output.is_absolute() else repository / output
    raw = read_regular_file(location / ACCOUNT, max_bytes=MAX_ACCOUNT_BYTES)
    if raw != expected:
        raise ValueError(
            "Storasjö account does not match the reviewed source projection"
        )
    return _receipt(raw)


def _receipt(raw: bytes) -> dict[str, Any]:
    account = json.loads(raw)
    return {
        "account_sha256": sha256(raw).hexdigest(),
        "reported_depth_comparisons": len(account["reported_depth_comparisons"]),
        "native_sample_rows": len(account["sample_roster"]),
        "legacy_selected_samples": account["legacy_holdout"]["selected_samples"],
        "candidate_splice_controls": len(account["candidate_physical_splice_controls"]),
        "provider_replacement": account["provider_replacement"],
        "physical_sample_identity": account["physical_sample_identity"],
    }


def main() -> None:
    """Publish or verify the Storasjö account against its reviewed sources."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("publish", "verify"))
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--responses", type=Path, required=True)
    parser.add_argument("--licence-root", type=Path, required=True)
    parser.add_argument("--repeat-review", type=Path, required=True)
    parser.add_argument("--registry-readback", type=Path, required=True)
    args = parser.parse_args()
    action = publish if args.action == "publish" else read_account
    try:
        result = action(
            args.repository,
            args.output,
            args.responses,
            args.licence_root,
            args.repeat_review,
            args.registry_readback,
        )
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
