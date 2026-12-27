"""Separate exact captured calculation bytes from present input admission."""

from collections.abc import Callable
import hashlib
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    validated_current_scientific_source,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles import (
    swedish_comparison_admission as subject,
)


def _sources(name: str) -> tuple[bytes, bytes]:
    filename = (
        "swedish_parameter_comparison_historical.py.txt"
        if name.endswith("swedish_parameter_transfer/comparison.py")
        else "swedish_parameter_sources_historical.py.txt"
    )
    old = read_regular_file(
        Path(__file__).with_name("fixtures") / filename, max_bytes=14455
    )
    identity = subject.HISTORICAL[name]
    assert len(old) == identity["bytes"]
    assert hashlib.sha256(old).hexdigest() == identity["sha256"]
    root = Path(__file__).resolve().parents[7]
    return old, (root / name).read_bytes()


def _capsule(
    root: Path,
    name: str,
    prefix: str,
    old: bytes,
    fresh: Callable[[], None] = lambda: None,
) -> Any:
    capture, lead = subject.CAPTURES[prefix]
    logical = lead + name
    return SimpleNamespace(
        repository=root,
        prefix=prefix,
        detached=frozenset({logical}),
        descriptor=SimpleNamespace(
            capture={"sha256": capture},
            members={logical: dict(subject.HISTORICAL[name])},
            groups=[{"resolved_paths": [(logical, name)]}],
        ),
        read_source=lambda member: old if member == logical else b"",
        fresh=fresh,
    )


def _write(root: Path, name: str, body: bytes) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return path


@pytest.mark.parametrize("name", sorted(subject.SOURCES))
def test_literal_fixture_and_current_inverse_require_no_git_history(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unavailable(*args: object, **kwargs: object) -> bytes:
        raise AssertionError("Historical fixtures must not require Git history")

    monkeypatch.setattr(subprocess, "check_output", unavailable)
    old, current = _sources(name)
    assert subject.swedish_comparison_admission_matches(name, old, current)
    assert not subject.swedish_comparison_admission_matches(name, old + b"\n", current)
    assert not subject.swedish_comparison_admission_matches(name, old, current + b"\n")
    assert not subject.swedish_comparison_admission_matches(
        name, old, current.replace(b"isinstance", b"not_isinstance", 1)
    )


@pytest.mark.parametrize("name", sorted(subject.SOURCES))
@pytest.mark.parametrize("prefix", sorted(subject.CAPTURES))
def test_dispatch_keeps_current_guards_and_historical_results_separate(
    tmp_path: Path, name: str, prefix: str
) -> None:
    old, current = _sources(name)
    path = _write(tmp_path, name, current)
    capsule = _capsule(tmp_path, name, prefix, old)
    logical = subject.CAPTURES[prefix][1] + name
    historical = {"path": name, **subject.HISTORICAL[name]}
    result = validated_current_scientific_source(tmp_path, historical, logical, capsule)
    assert result is not None
    assert result["whole_old_module_reconstructed"] is True
    assert result["historical_outputs_regenerated"] is False
    assert result["historical_native_execution_equal_current_claimed"] is False
    path.write_bytes(old)
    assert (
        validated_current_scientific_source(tmp_path, historical, logical, capsule)
        is None
    )


@pytest.mark.parametrize("name", sorted(subject.SOURCES))
@pytest.mark.parametrize("mutation", ["capture", "member", "alias", "detached"])
def test_foreign_or_changed_capture_binding_refuses(
    tmp_path: Path, name: str, mutation: str
) -> None:
    old, current = _sources(name)
    _write(tmp_path, name, current)
    prefix = next(iter(subject.CAPTURES))
    capsule = _capsule(tmp_path, name, prefix, old)
    logical = subject.CAPTURES[prefix][1] + name
    if mutation == "capture":
        capsule.descriptor.capture["sha256"] = "0" * 64
    elif mutation == "member":
        capsule.descriptor.members[logical] = {"bytes": 0, "sha256": "0" * 64}
    elif mutation == "alias":
        capsule.descriptor.groups = [{"resolved_paths": [(logical, "foreign.py")]}]
    else:
        capsule.detached = frozenset()
    with pytest.raises(ReportRebuildError, match="capture binding differs"):
        validated_current_scientific_source(
            tmp_path, {"path": name, **subject.HISTORICAL[name]}, logical, capsule
        )


@pytest.mark.parametrize("name", sorted(subject.SOURCES))
def test_current_source_mutation_during_capture_recheck_refuses(
    tmp_path: Path, name: str
) -> None:
    old, current = _sources(name)
    path = _write(tmp_path, name, current)
    calls = 0

    def mutate() -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            path.write_bytes(current + b"\n")

    prefix = next(iter(subject.CAPTURES))
    capsule = _capsule(tmp_path, name, prefix, old, mutate)
    with pytest.raises(ReportRebuildError, match="stable and bounded"):
        validated_current_scientific_source(
            tmp_path,
            {"path": name, **subject.HISTORICAL[name]},
            subject.CAPTURES[prefix][1] + name,
            capsule,
        )
