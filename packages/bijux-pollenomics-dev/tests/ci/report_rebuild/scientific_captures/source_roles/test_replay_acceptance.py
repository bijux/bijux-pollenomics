"""Bind current acceptance checks without resealing old captured execution."""

from collections.abc import Callable
import hashlib
import json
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
    replay_acceptance as subject,
)

ROOT = Path(__file__).resolve().parents[7]


@pytest.mark.parametrize("prefix", sorted(subject.CAPTURES))
def test_exact_source_members_match_independent_tracked_transport(prefix: str) -> None:
    """Hash-addressed members are full identities, never path prefixes."""
    descriptor = json.loads((ROOT / prefix / "source-transport.json").read_bytes())
    assert subject.CAPTURES[prefix][0] == descriptor["capture"]["sha256"]
    for name in subject.SOURCES:
        actual = tuple(
            sorted(
                member
                for group in descriptor["git_groups"]
                for member, owner in group["paths"]
                if owner == name
            )
        )
        assert actual
        assert subject.CAPTURES[prefix][1][name] == actual


def test_capture_population_matches_independent_transport_inventory() -> None:
    found = set()
    for path in (ROOT / "data").rglob("source-transport.json"):
        descriptor = json.loads(path.read_bytes())
        if any(
            owner in subject.SOURCES
            for group in descriptor.get("git_groups", [])
            for _member, owner in group.get("paths", [])
        ):
            found.add(path.parent.relative_to(ROOT).as_posix())
    assert found == set(subject.CAPTURES)


def _sources(name: str) -> tuple[bytes, bytes]:
    """Use independently retained fixtures, never a current-source inverse oracle."""
    filename = (
        "counting_acceptance_historical.py.txt"
        if name.endswith("/counting_coverage.py")
        else "transfer_acceptance_historical.py.txt"
    )
    old = read_regular_file(
        Path(__file__).with_name("fixtures") / filename, max_bytes=22000
    )
    assert len(old) == subject.HISTORICAL[name]["bytes"]
    assert hashlib.sha256(old).hexdigest() == subject.HISTORICAL[name]["sha256"]
    root = Path(__file__).resolve().parents[7]
    return old, (root / name).read_bytes()


def _capsule(
    root: Path,
    name: str,
    prefix: str,
    old: bytes,
    fresh: Callable[[], None] = lambda: None,
) -> Any:
    """Model authenticated transport metadata for bounded adverse controls."""
    capture, members = subject.CAPTURES[prefix]
    aliases = members[name]
    return SimpleNamespace(
        repository=root,
        prefix=prefix,
        detached=frozenset(aliases),
        descriptor=SimpleNamespace(
            capture={"sha256": capture},
            members={alias: dict(subject.HISTORICAL[name]) for alias in aliases},
            groups=[{"resolved_paths": [(alias, name) for alias in aliases]}],
        ),
        read_source=lambda member: old if member in aliases else b"",
        fresh=fresh,
    )


def _write(root: Path, name: str, body: bytes) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return path


@pytest.mark.parametrize("name", sorted(subject.SOURCES))
def test_independent_old_body_and_reviewed_spans_need_no_git_history(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unavailable(*args: object, **kwargs: object) -> bytes:
        raise AssertionError("Source witnesses must be portable in shallow checkouts")

    monkeypatch.setattr(subprocess, "check_output", unavailable)
    old, current = _sources(name)
    assert subject.replay_acceptance_matches(name, old, current)
    assert not subject.replay_acceptance_matches(name, old + b"\n", current)
    assert not subject.replay_acceptance_matches(name, old, current + b"\n")
    assert not subject.replay_acceptance_matches(
        name, old, current.replace(b"raise ValueError", b"raise RuntimeError", 1)
    )


@pytest.mark.parametrize("name", sorted(subject.SOURCES))
@pytest.mark.parametrize("prefix", sorted(subject.CAPTURES))
def test_dispatch_qualifies_only_bounded_current_checks_and_prior_reader_extraction(
    tmp_path: Path, name: str, prefix: str
) -> None:
    old, current = _sources(name)
    path = _write(tmp_path, name, current)
    capsule = _capsule(tmp_path, name, prefix, old)
    for logical in subject.CAPTURES[prefix][1][name]:
        result = validated_current_scientific_source(
            tmp_path, {"path": name, **subject.HISTORICAL[name]}, logical, capsule
        )
        assert result is not None
        assert result["whole_old_module_reconstructed"] is True
        assert result["historical_outputs_regenerated"] is False
        assert result["historical_native_execution_equal_current_claimed"] is False
    path.write_bytes(old)
    assert (
        validated_current_scientific_source(
            tmp_path,
            {"path": name, **subject.HISTORICAL[name]},
            subject.CAPTURES[prefix][1][name][0],
            capsule,
        )
        is None
    )


@pytest.mark.parametrize("name", sorted(subject.SOURCES))
@pytest.mark.parametrize("mutation", ["capture", "member", "alias", "detached", "body"])
def test_foreign_or_mutated_capture_cannot_qualify_current_checks(
    tmp_path: Path, name: str, mutation: str
) -> None:
    old, current = _sources(name)
    _write(tmp_path, name, current)
    prefix = next(iter(subject.CAPTURES))
    capsule = _capsule(tmp_path, name, prefix, old)
    logical = subject.CAPTURES[prefix][1][name][0]
    if mutation == "capture":
        capsule.descriptor.capture["sha256"] = "0" * 64
    elif mutation == "member":
        capsule.descriptor.members[logical] = {"bytes": 0, "sha256": "0" * 64}
    elif mutation == "alias":
        capsule.descriptor.groups = []
    elif mutation == "detached":
        capsule.detached = frozenset()
    else:
        capsule.read_source = lambda _member: old + b"\n"
    with pytest.raises(ReportRebuildError):
        subject.validated_replay_acceptance(
            tmp_path, {"path": name, **subject.HISTORICAL[name]}, logical, capsule
        )


@pytest.mark.parametrize("name", sorted(subject.SOURCES))
def test_current_source_mutation_during_capture_recheck_refuses(
    tmp_path: Path, name: str
) -> None:
    old, current = _sources(name)
    path = _write(tmp_path, name, current)
    prefix = next(iter(subject.CAPTURES))

    def change_source() -> None:
        path.write_bytes(current + b"\n")

    capsule = _capsule(tmp_path, name, prefix, old, change_source)
    with pytest.raises(ReportRebuildError):
        subject.validated_replay_acceptance(
            tmp_path,
            {"path": name, **subject.HISTORICAL[name]},
            subject.CAPTURES[prefix][1][name][0],
            capsule,
        )
