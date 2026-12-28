"""Exercise the actual retained optimizer members and current LandClim role."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import cast

import pytest

from bijux_pollenomics.core.filesystem import BoundedInputTree
from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.retained_source import SourceCapsule
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    validated_current_scientific_source,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles import (
    landclim_correspondence as subject,
)


def _git(repository: Path, revision: str, relative: str) -> bytes:
    return subprocess.check_output(
        ["git", "-C", str(repository), "show", f"{revision}:{relative}"]
    )


@pytest.mark.parametrize("name", sorted(subject.LANDCLIM_CORRESPONDENCE_SOURCES))
@pytest.mark.parametrize("drift", ["none", "revision", "support"])
def test_optimizer_reads_exact_current_correspondence(
    name: str, drift: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / ".git").exists()
    )
    prefix = subject.OPTIMIZER_CAPTURE
    packet = json.loads(_git(repository, "HEAD", prefix + "/capture.json"))
    transport = json.loads(_git(repository, "HEAD", prefix + "/source-transport.json"))
    (row,) = [
        row
        for row in packet["current_scientific_source_projection"]
        if row["path"] == name
    ]
    (group,) = [
        group
        for group in transport["git_groups"]
        if any(path == name for _, path in group["paths"])
    ]
    (logical,) = [member for member, path in group["paths"] if path == name]
    original = _git(repository, group["source_revision"], name)
    owner = {
        **group,
        "resolved_paths": group["paths"],
        "source_revision": (
            "a" * 40 if drift == "revision" else group["source_revision"]
        ),
    }

    def read_source(requested: str) -> bytes:
        assert requested == logical
        return original

    capsule = cast(
        SourceCapsule,
        SimpleNamespace(
            repository=repository,
            prefix=prefix,
            descriptor=SimpleNamespace(
                capture_name="capture.json",
                capture=transport["capture"],
                groups=[owner],
                members={logical: {key: row[key] for key in ("bytes", "sha256")}},
            ),
            detached=frozenset({logical}),
            read_source=read_source,
            fresh=lambda: None,
        ),
    )
    if drift == "support":
        read = BoundedInputTree.read

        def altered(
            tree: BoundedInputTree, path: Path, *, max_bytes: int | None = None
        ) -> bytes:
            body = read(tree, path, max_bytes=max_bytes)
            return b"!" + body[1:] if path.name == "replay_support.py" else body

        monkeypatch.setattr(BoundedInputTree, "read", altered)
    if drift != "none":
        message = (
            "historical binding" if drift == "revision" else "current correspondence"
        )
        with pytest.raises(ReportRebuildError, match=message):
            validated_current_scientific_source(repository, row, logical, capsule)
    else:
        current = validated_current_scientific_source(repository, row, logical, capsule)
        assert current is not None
        assert current["original_member"] == logical
        assert (
            current["classification"]
            == "landclim_replay_correspondence_historical_transport"
        )
        assert current["current_execution_claimed"] is False
