"""Exact historical/current LOESS custody remains separate from native results."""

from __future__ import annotations

from collections.abc import Callable
import hashlib
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.ownership import ReportOwnershipError
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    validated_current_scientific_source,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles import (
    loess_neighborhoods as subject,
)


def _historical_source(path: Path) -> bytes:
    old = read_regular_file(path, max_bytes=5972)
    if (
        len(old) != subject.HISTORICAL["bytes"]
        or hashlib.sha256(old).hexdigest() != subject.HISTORICAL["sha256"]
    ):
        raise ValueError("Historical LOESS fixture identity differs")
    return old


def _sources() -> tuple[bytes, bytes]:
    root = Path(__file__).resolve().parents[7]
    old = _historical_source(
        Path(__file__).with_name("fixtures") / "loess_historical.py.txt"
    )
    return old, (root / subject.SOURCE).read_bytes()


def test_historical_fixture_has_no_git_history_dependency(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unavailable(*args: object, **kwargs: object) -> bytes:
        raise AssertionError("Historical fixture must not request Git objects")

    monkeypatch.setattr(subprocess, "check_output", unavailable)
    old, current = _sources()
    assert subject.loess_neighborhoods_match(old, current)


@pytest.mark.parametrize("mutation", ["changed", "truncated", "oversized"])
def test_historical_fixture_rejects_different_literal_bytes(
    tmp_path: Path, mutation: str
) -> None:
    old, _ = _sources()
    raw = (
        old.replace(b"degree: int = 2", b"degree: int = 1", 1)
        if mutation == "changed"
        else old[:-1]
        if mutation == "truncated"
        else old + b"\n"
    )
    path = tmp_path / "historical-source.txt"
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        _historical_source(path)


def _capsule(root: Path, old: bytes, fresh: Callable[[], None] = lambda: None) -> Any:
    return SimpleNamespace(
        repository=root,
        prefix=subject.CAPTURE,
        detached=frozenset({subject.LOGICAL}),
        descriptor=SimpleNamespace(
            capture={"sha256": subject.CAPTURE_SHA256},
            members={subject.LOGICAL: dict(subject.HISTORICAL)},
            groups=[{"resolved_paths": [(subject.LOGICAL, subject.SOURCE)]}],
        ),
        read_source=lambda logical: old if logical == subject.LOGICAL else b"",
        fresh=fresh,
    )


def _write(root: Path, raw: bytes) -> Path:
    path = root / subject.SOURCE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return path


def test_complete_inverse_refuses_unreviewed_current_or_historical_source() -> None:
    old, current = _sources()
    assert subject.loess_neighborhoods_match(old, current)
    assert not subject.loess_neighborhoods_match(old + b"\n", current)
    assert not subject.loess_neighborhoods_match(old, current + b"\n")
    assert not subject.loess_neighborhoods_match(old, old)
    assert not subject.loess_neighborhoods_match(
        old, current.replace(b"rank != 3", b"rank != 2")
    )
    assert not subject.loess_neighborhoods_match(
        old, current.replace(b"cond=100 *", b"cond=200 *")
    )
    assert not subject.loess_neighborhoods_match(
        old, current.replace(b"        if np.ma.is_masked(x):", b"        if False:")
    )


def test_actual_dispatch_keeps_qualified_current_and_historical_roles_distinct(
    tmp_path: Path,
) -> None:
    old, current = _sources()
    _write(tmp_path, current)
    capsule = _capsule(tmp_path, old)
    historical = {"path": subject.SOURCE, **subject.HISTORICAL}
    actual = validated_current_scientific_source(
        tmp_path, historical, subject.LOGICAL, capsule
    )
    assert actual is not None
    assert actual["classification"] == "loess_mask_and_rank_refusals"
    assert actual["whole_old_module_reconstructed"] is True
    assert actual["historical_native_software_equal_current_claimed"] is False
    assert actual["historical_numeric_outputs_regenerated"] is False
    _write(tmp_path, old)
    capsule.prefix = "unrelated-capture"
    assert (
        validated_current_scientific_source(
            tmp_path, historical, subject.LOGICAL, capsule
        )
        is None
    )


@pytest.mark.parametrize("field", ["capture", "prefix", "members", "owner", "logical"])
def test_current_refusal_role_requires_the_exact_optimizer_source_binding(
    tmp_path: Path, field: str
) -> None:
    old, current = _sources()
    _write(tmp_path, current)
    capsule = _capsule(tmp_path, old)
    logical = subject.LOGICAL
    if field == "capture":
        capsule.descriptor.capture["sha256"] = "0" * 64
    elif field == "prefix":
        capsule.prefix = "unrelated-capture"
    elif field == "members":
        capsule.descriptor.members[subject.LOGICAL] = {
            "bytes": len(old),
            "sha256": "0" * 64,
        }
    elif field == "owner":
        capsule.descriptor.groups = [
            {"resolved_paths": [(subject.LOGICAL, "foreign.py")]}
        ]
    else:
        logical = "unrelated/" + subject.SOURCE
    message = "member differs" if field == "logical" else "capture binding"
    with pytest.raises(ReportRebuildError, match=message):
        validated_current_scientific_source(
            tmp_path, {"path": subject.SOURCE, **subject.HISTORICAL}, logical, capsule
        )


@pytest.mark.parametrize("mutation", ["content", "replacement", "hardlink", "symlink"])
def test_current_source_remains_single_link_and_stable(
    tmp_path: Path, mutation: str
) -> None:
    old, current = _sources()
    path = _write(tmp_path, current)

    def mutate() -> None:
        if mutation == "content":
            path.write_bytes(current.replace(b"rank != 3", b"rank != 2"))
        elif mutation == "replacement":
            other = path.with_suffix(".replacement")
            other.write_bytes(current)
            other.replace(path)

    if mutation in {"hardlink", "symlink"}:
        other = path.with_suffix(".other")
        path.rename(other)
        if mutation == "hardlink":
            os.link(other, path)
        else:
            path.symlink_to(other)
    capsule = _capsule(tmp_path, old, mutate)
    with pytest.raises((ReportRebuildError, ReportOwnershipError)):
        validated_current_scientific_source(
            tmp_path,
            {"path": subject.SOURCE, **subject.HISTORICAL},
            subject.LOGICAL,
            capsule,
        )
