"""Publish one complete analytical report without replacing an accepted output."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import secrets

from bijux_pollenomics.core import owned_tree
from bijux_pollenomics.core.filesystem import DirectoryAnchor, OwnedTreeWriter
from bijux_pollenomics.core.owned_tree import publish_new_output_tree

from . import computation
from .custody import ExecutionCapture
from .reading import read_report


def publish_report(destination: Path, *, repository: Path | None = None) -> str:
    """Recheck executed inputs before exclusively attaching an entire result.

    Failed staging directories retain diagnostics without a completed manifest.
    Every successful run needs a new destination; there is no implicit warm
    cache authority or replacement of a previous report.
    """
    capture = ExecutionCapture.capture(repository)
    destination = destination.absolute()
    if os.path.lexists(destination):
        raise FileExistsError(destination)
    with DirectoryAnchor(destination.parent) as parent:
        roots = (
            capture.engine_root,
            Path(__file__).absolute().parent,
            Path(owned_tree.__file__).absolute().parent,
        )
        if any(
            destination.is_relative_to(root) or root.is_relative_to(destination)
            for root in roots
        ):
            raise ValueError("Report output must be disjoint from executed sources")
        csv_bytes, report = computation.compute(capture)
        capture.check()
        protocol = {"rings": 10, "repeats": 2, "stochastic": False, "error": False}
        if json.dumps(
            computation.PROTOCOL, sort_keys=True, allow_nan=False
        ) != json.dumps(protocol, sort_keys=True):
            raise ValueError("Diagnostic protocol changed during calculation")
        stage = destination.parent / (
            "." + destination.name + ".pending-" + secrets.token_hex(8)
        )
        with OwnedTreeWriter(
            stage,
            max_files=3,
            max_bytes=4 * 1024 * 1024,
            private=True,
            expected_parent=parent.identity[:2],
        ) as writer:
            encoded = (
                json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
            ).encode()
            writer.write_bytes("ring-cover.csv", csv_bytes)
            writer.write_bytes("report.json", encoded)
            capture.check()
            if json.dumps(
                computation.PROTOCOL, sort_keys=True, allow_nan=False
            ) != json.dumps(protocol, sort_keys=True):
                raise ValueError("Diagnostic protocol changed during serialization")
            manifest = (
                json.dumps(
                    {
                        "schema_version": "analytical-love-report-manifest.v1",
                        "members": {
                            "report.json": hashlib.sha256(encoded).hexdigest(),
                            "ring-cover.csv": hashlib.sha256(csv_bytes).hexdigest(),
                        },
                    },
                    sort_keys=True,
                    indent=2,
                )
                + "\n"
            ).encode()
            # The completed manifest is the last authored member.
            writer.write_bytes("manifest.json", manifest)
            pin = hashlib.sha256(manifest).hexdigest()
            read_report(stage, expected_manifest_sha256=pin)
            writer.validate_publication_attachment(stage)
            parent.check()
            capture.check()
            publish_new_output_tree(
                final_output_root=destination, staging_output_root=stage
            )
            parent.check()
            writer.validate_publication_attachment(destination)
        return pin
