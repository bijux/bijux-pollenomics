"""Publish the bounded land-use ancestry account through an owned directory."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ....ci.report_rebuild.contracts import ReportRebuildError
from . import account

OWNER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/land_use/ancestry/publication.py"
)


def publish(repository: Path, destination: Path) -> None:
    """Write public metadata only; no restricted source members are exported."""
    root = repository.resolve(strict=True)
    target = destination if destination.is_absolute() else root / destination
    if target.exists() or target.is_symlink():
        raise ValueError("Output must be an absent directory under artifacts")
    try:
        target = require_absent_artifact_output(root, target)
    except ReportRebuildError as error:
        raise ValueError(
            "Output must be an absent directory under artifacts"
        ) from error
    parent = target.parent.stat(follow_symlinks=False)
    owner = root / OWNER
    if (
        __file__ is None
        or owner.is_symlink()
        or Path(__file__).resolve() != owner.resolve()
    ):
        raise ValueError("Loaded publication owner differs from selected checkout")
    owner_sha = hashlib.sha256(owner.read_bytes()).hexdigest()
    result = account.review(root)
    raw = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if (
        account.review(root) != result
        or hashlib.sha256(owner.read_bytes()).hexdigest() != owner_sha
    ):
        raise ValueError("Source or owner changed while preparing publication")
    with OwnedTreeWriter(
        target,
        max_bytes=len(raw),
        max_files=1,
        expected_parent=(parent.st_dev, parent.st_ino),
    ) as writer:
        writer.write_bytes("account.json", raw)
        writer.validate_publication_attachment(target)


def main() -> None:
    """Run the bounded ancestry-account publisher."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    publish(args.repository, args.destination)


if __name__ == "__main__":
    main()
