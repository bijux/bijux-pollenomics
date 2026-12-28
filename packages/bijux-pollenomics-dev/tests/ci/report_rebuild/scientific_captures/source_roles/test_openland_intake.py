"""Exercise the OpenLand guard against its actual optimizer capture role."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import cast

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.retained_source import SourceCapsule
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.author_optimizer_diagnostics import (
    _optimizer_projection_accounting,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    validated_current_scientific_source,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles import (
    openland_intake as subject,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles.landclim_correspondence import (
    OPTIMIZER_CAPTURE,
)


@pytest.mark.parametrize("drift", ["none", "capsule", "revision", "byte"])
def test_optimizer_accepts_only_the_inventoried_openland_guard(
    tmp_path: Path, drift: str
) -> None:
    repository = Path(__file__).resolve().parents[7]

    def git_bytes(revision: str, relative: str) -> bytes:
        return subprocess.check_output(
            ["git", "--no-replace-objects", "show", f"{revision}:{relative}"],
            cwd=repository,
        )

    path = subject.INTAKE_PRODUCER
    packet = json.loads(git_bytes("HEAD", OPTIMIZER_CAPTURE + "/capture.json"))
    transport = json.loads(
        git_bytes("HEAD", OPTIMIZER_CAPTURE + "/source-transport.json")
    )
    (row,) = [
        row
        for row in packet["current_scientific_source_projection"]
        if row["path"] == path
    ]
    (group,) = [
        group
        for group in transport["git_groups"]
        if any(name == path for _, name in group["paths"])
    ]
    (logical,) = [member for member, name in group["paths"] if name == path]
    original = git_bytes(group["source_revision"], path)
    group["resolved_paths"] = group["paths"]
    if drift == "revision":
        group["source_revision"] = "0" * 40
    current_source = tmp_path / path
    current_source.parent.mkdir(parents=True)
    current = (repository / path).read_bytes()
    assert subject.intake_byte_count_guard_matches(original, current)
    current_source.write_bytes(current + b"\n" if drift == "byte" else current)
    capsule = cast(
        SourceCapsule,
        SimpleNamespace(
            repository=tmp_path.resolve(),
            prefix="foreign-capsule" if drift == "capsule" else OPTIMIZER_CAPTURE,
            descriptor=SimpleNamespace(
                capture_name="capture.json",
                capture=transport["capture"],
                groups=[group],
                members={logical: {key: row[key] for key in ("bytes", "sha256")}},
            ),
            detached=frozenset({logical}),
            read_source=lambda _: original,
            fresh=lambda: None,
        ),
    )
    if drift != "none":
        with pytest.raises(
            ReportRebuildError, match="Scientific source differs|Optimizer OpenLand"
        ):
            validated_current_scientific_source(tmp_path, row, logical, capsule)
    else:
        role = validated_current_scientific_source(tmp_path, row, logical, capsule)
        assert role is not None
        assert (
            role["classification"] == "openland_byte_count_guard_historical_transport"
        )
        assert role["original_member"] == logical
        assert role["current_execution_claimed"] is False
        accounting = _optimizer_projection_accounting([role], [])
        assert accounting["historical_only_projection_roles"] == [role]
        assert accounting["current_scientific_projection"] == 2071
