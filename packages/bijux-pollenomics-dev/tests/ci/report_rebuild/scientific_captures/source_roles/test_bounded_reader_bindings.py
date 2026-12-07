from __future__ import annotations

import hashlib
from pathlib import Path
import subprocess
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    validated_current_scientific_source,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles import (
    author_snapshot_reader,
    qualification_dispatch_reader,
    two_grid_descriptor_reader,
)


@pytest.mark.parametrize(
    "role",
    [author_snapshot_reader, qualification_dispatch_reader, two_grid_descriptor_reader],
)
def test_other_historical_identity_retains_strict_equal_byte_behavior(
    tmp_path: Path, role: ModuleType
) -> None:
    root = tmp_path.resolve()
    path = root / role.SOURCE
    path.parent.mkdir(parents=True)
    body = b"x" * (role._MAX_BYTES + 1)
    path.write_bytes(body)
    historical = {
        "path": role.SOURCE,
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
    }
    capsule: Any = SimpleNamespace(read_source=lambda _: body, detached=frozenset())
    assert (
        validated_current_scientific_source(
            root, historical, "another-capture", capsule
        )
        is None
    )


@pytest.mark.parametrize(
    "role",
    [author_snapshot_reader, qualification_dispatch_reader, two_grid_descriptor_reader],
)
@pytest.mark.parametrize(
    "alter",
    [
        "prefix",
        "descriptor",
        "detached",
        "member",
        "owner",
        "logical",
        "captured",
        "extra",
    ],
)
def test_actual_dispatch_refuses_wrong_binding_or_extra_drift(
    tmp_path: Path, role: ModuleType, alter: str
) -> None:
    root = tmp_path.resolve()
    path = root / role.SOURCE
    path.parent.mkdir(parents=True)
    repository = Path(__file__).resolve().parents[7]
    old = subprocess.check_output(
        [
            "git",
            "--no-replace-objects",
            "show",
            "39b052c4fc54c69aeb7b140378ca11a15488a544:" + role.SOURCE,
        ],
        cwd=repository,
    )
    current = (repository / role.SOURCE).read_bytes()
    path.write_bytes(current + (b"\n" if alter == "extra" else b""))
    logical = role.LOGICAL + (".other" if alter == "logical" else "")
    descriptor = SimpleNamespace(
        capture={"sha256": "0" * 64 if alter == "descriptor" else role.CAPTURE_SHA256},
        members={
            role.LOGICAL: {"bytes": 0, "sha256": "0" * 64}
            if alter == "member"
            else role.HISTORICAL
        },
        groups=[
            {
                "resolved_paths": [
                    (role.LOGICAL, "unrelated.py" if alter == "owner" else role.SOURCE)
                ]
            }
        ],
    )
    capsule: Any = SimpleNamespace(
        repository=root,
        prefix="other" if alter == "prefix" else role.CAPTURE,
        detached=frozenset() if alter == "detached" else frozenset({role.LOGICAL}),
        descriptor=descriptor,
        read_source=lambda _: old + (b"x" if alter == "captured" else b""),
        fresh=lambda: None,
    )
    with pytest.raises(ReportRebuildError):
        validated_current_scientific_source(
            root, {"path": role.SOURCE, **role.HISTORICAL}, logical, capsule
        )
