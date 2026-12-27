"""Reconcile a pinned private register to its identified relational source frame."""

from __future__ import annotations

import argparse
import hashlib
import inspect
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.core.filesystem import OwnedTreeWriter, read_regular_file
from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)
from bijux_pollenomics_dev.source_completion.swedish_register import capture, model
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership import (
    check,
)
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership.check import (
    expected_occurrences,
    verify_register,
)


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _runtime_sources(root: Path) -> dict[str, bytes]:
    prefix = Path(
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_register"
    )
    modules = (
        (Path(__file__), prefix / "occurrence_ownership/audit.py"),
        (Path(check.__file__), prefix / "occurrence_ownership/check.py"),
        (Path(capture.__file__), prefix / "capture.py"),
        (Path(model.__file__), prefix / "model.py"),
    )
    if (
        expected_occurrences is not check.expected_occurrences
        or verify_register is not check.verify_register
        or inspect.getmodule(expected_occurrences) is not check
        or inspect.getmodule(verify_register) is not check
        or inspect.getmodule(capture._surface) is not capture
        or inspect.getmodule(capture.capture) is not capture
        or vars(capture)["expected_occurrences"] is not expected_occurrences
        or vars(capture)["verify_register"] is not verify_register
        or vars(capture)["reconcile_register"] is not model.reconcile_register
        or vars(capture)["register_records"] is not model.register_records
    ):
        raise ValueError("Imported checker or producer callable owner differs")
    result: dict[str, bytes] = {}
    for loaded, relative in modules:
        expected = root / relative
        if loaded.resolve(strict=True) != expected.resolve(strict=True):
            raise ValueError("Loaded source owner differs from selected checkout")
        result[str(relative)] = read_regular_file(expected, max_bytes=4 * 1024 * 1024)
    return result


def audit(
    source_root: Path, query: Path, register: Path, register_sha256: str
) -> dict[str, Any]:
    """Refuse until the full source frame has verified use authority.

    Metadata and geometry-derived country labels need separate, source-scoped
    authorization for this purpose. An unassessed register or a caller-supplied
    claim is not an affirmative grant. No source input is opened here.
    """
    raise SourceUseRefusal(
        "Source occurrence audit requires verified metadata and "
        "geometry-derived country-use authority for every source in the frame"
    )


def publish(
    repository: Path,
    source_root: Path,
    query: Path,
    register: Path,
    register_sha256: str,
    output: Path,
) -> None:
    """Write a new private receipt after source and register identity checks."""
    root = repository.resolve(strict=True)
    destination = require_absent_artifact_output(root, output)
    parent = destination.parent.stat(follow_symlinks=False)
    runtime_sources = _runtime_sources(root)
    result = audit(source_root, query, register, register_sha256)
    result["repository_head"] = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    result["executing_source_sha256"] = {
        path: _sha(raw) for path, raw in runtime_sources.items()
    }
    if _runtime_sources(root) != runtime_sources:
        raise ValueError("Runtime source owners changed during the audit")
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with OwnedTreeWriter(
        destination,
        max_bytes=len(raw),
        max_files=1,
        private=True,
        expected_parent=(parent.st_dev, parent.st_ino),
    ) as writer:
        writer.write_bytes("occurrences.json", raw)
        if _runtime_sources(root) != runtime_sources:
            raise ValueError("Runtime source owners changed during publication")
        writer.validate_publication_attachment(destination)


def main() -> None:
    """Read a source frame and publish a private, reversible occurrence receipt."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repository", "source-root", "query", "register", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--register-sha256", required=True)
    args = parser.parse_args()
    publish(
        args.repository,
        args.source_root,
        args.query,
        args.register,
        args.register_sha256,
        args.output,
    )


if __name__ == "__main__":
    main()
