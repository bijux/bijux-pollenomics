"""Bind parallel formal audit results to complete same-run source selections."""

from __future__ import annotations

from collections.abc import Callable
import hashlib
import json
from pathlib import Path
import re

SHARD_COUNT = 2
KINDS = ("sources", "axioms")


def partition(keys: tuple[str, ...], shard: int, count: int) -> tuple[str, ...]:
    """Assign each distinct source identity to one fixed audit shard."""
    if (
        type(count) is not int
        or count != SHARD_COUNT
        or type(shard) is not int
        or not 0 <= shard < count
    ):
        raise ValueError("Invalid audit shard")
    if (
        not keys
        or any(type(key) is not str or not key for key in keys)
        or len(set(keys)) != len(keys)
    ):
        raise ValueError("Audit identities must be distinct nonempty strings")
    selected = keys[shard::count]
    if not selected:
        raise ValueError("Audit shard must not be empty")
    return selected


def candidate(
    build: bytes,
    keys: tuple[str, ...],
    shard: int,
    count: int,
    *,
    kind: str,
    head: str,
    run: str,
) -> bytes:
    """Describe a completed shard of one receipt-bound workflow run."""
    if (
        type(build) is not bytes
        or not build
        or kind not in KINDS
        or not re.fullmatch(r"[0-9a-f]{40}", head)
        or not run.isascii()
        or not run.isdecimal()
    ):
        raise ValueError("Invalid audit shard identity")
    selected = partition(keys, shard, count)
    data = {
        "schema_version": "formal-audit-shard.v1",
        "kind": kind,
        "head": head,
        "run": run,
        "build_receipt": hashlib.sha256(build).hexdigest(),
        "registry": hashlib.sha256(
            json.dumps(keys, separators=(",", ":")).encode()
        ).hexdigest(),
        "shard": shard,
        "shard_count": count,
        "keys": list(selected),
        "status": "passed",
    }
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


def combine(
    builds: tuple[bytes, ...],
    receipts: tuple[bytes, ...],
    keys: tuple[str, ...],
    *,
    kind: str,
    head: str,
    run: str,
) -> bytes:
    """Require the exact shard set, registry and build identity."""
    if (
        len(builds) != SHARD_COUNT
        or len(receipts) != SHARD_COUNT
        or not builds[0]
        or any(value != builds[0] for value in builds)
    ):
        raise ValueError("Audit shards have missing or different build receipts")
    expected = {
        candidate(builds[0], keys, i, SHARD_COUNT, kind=kind, head=head, run=run)
        for i in range(SHARD_COUNT)
    }
    if len(set(receipts)) != SHARD_COUNT or set(receipts) != expected:
        raise ValueError("Audit shard coverage or identity differs")
    return builds[0]


def publish(
    source_builds: tuple[bytes, ...],
    source_receipts: tuple[bytes, ...],
    source_keys: tuple[str, ...],
    axiom_builds: tuple[bytes, ...],
    axiom_receipts: tuple[bytes, ...],
    axiom_keys: tuple[str, ...],
    *,
    head: str,
    run: str,
) -> tuple[bytes, bytes]:
    """Publish the existing audit receipt only after both complete shard sets agree."""
    source_build = combine(
        source_builds, source_receipts, source_keys, kind="sources", head=head, run=run
    )
    axiom_build = combine(
        axiom_builds, axiom_receipts, axiom_keys, kind="axioms", head=head, run=run
    )
    if source_build != axiom_build:
        raise ValueError("Source and axiom shards refer to different builds")
    final = {
        "build_receipt": hashlib.sha256(source_build).hexdigest(),
        "status": "passed",
    }
    return source_build, json.dumps(final, sort_keys=True).encode()


def source_keys(formal: Path, audit_paths: tuple[str, ...]) -> tuple[str, ...]:
    """Select the authored Lean sources checked outside the named axiom audits."""
    sources = tuple(sorted(formal.glob("*.lean"))) + tuple(
        sorted(
            path
            for domain in ("Pollenomics", "Tests")
            for path in (formal / domain).rglob("*.lean")
        )
    )
    excluded = set(audit_paths)
    return tuple(
        path.relative_to(formal).as_posix()
        for path in sources
        if path.relative_to(formal).as_posix() not in excluded
    )


def axiom_keys(registry: tuple[tuple[str, str, str], ...]) -> tuple[str, ...]:
    """Bind each audit's path, intended theorem and output identity."""
    return tuple(json.dumps(item, separators=(",", ":")) for item in registry)


def _regular_bytes(path: Path) -> bytes:
    if (
        path.is_symlink()
        or not path.is_file()
        or path.stat().st_nlink != 1
        or path.stat().st_size > 4 * 1024 * 1024
    ):
        raise ValueError("Audit shard artifact is missing, linked or too large")
    return path.read_bytes()


def publish_artifacts(
    input_root: Path,
    output_root: Path,
    source_keys_: tuple[str, ...],
    axiom_keys_: tuple[str, ...],
    *,
    head: str,
    run: str,
    verify_identity: Callable[[], None] | None = None,
) -> None:
    """Validate named same-run shard artifacts before writing the legacy receipt."""
    source_dirs = tuple(
        input_root / f"formal-source-candidate-{i}" for i in range(SHARD_COUNT)
    )
    axiom_dirs = tuple(
        input_root / f"formal-axiom-candidate-{i}" for i in range(SHARD_COUNT)
    )
    if (
        input_root.is_symlink()
        or not input_root.is_dir()
        or any(
            path.is_symlink() or not path.is_dir()
            for path in (*source_dirs, *axiom_dirs)
        )
    ):
        raise ValueError("Audit shard artifact directories are missing or linked")
    expected_dirs = {path.name for path in (*source_dirs, *axiom_dirs)}
    if {path.name for path in input_root.iterdir()} != expected_dirs:
        raise ValueError("Audit shard artifact set differs")
    if any(
        {child.name for child in path.iterdir()} != {"build.json", "shard.json"}
        for path in (*source_dirs, *axiom_dirs)
    ):
        raise ValueError("Audit shard artifact contents differ")
    build, receipt = publish(
        tuple(_regular_bytes(path / "build.json") for path in source_dirs),
        tuple(_regular_bytes(path / "shard.json") for path in source_dirs),
        source_keys_,
        tuple(_regular_bytes(path / "build.json") for path in axiom_dirs),
        tuple(_regular_bytes(path / "shard.json") for path in axiom_dirs),
        axiom_keys_,
        head=head,
        run=run,
    )
    if verify_identity is not None:
        verify_identity()
    if output_root.is_symlink() or not output_root.is_dir():
        raise ValueError("Audit output must be a real directory")
    for name, content in (("build.json", build), ("audit.json", receipt)):
        with (output_root / name).open("xb") as stream:
            stream.write(content)


def main() -> None:
    """Publish only the complete audit for the exact workflow checkout and run."""
    import argparse

    from . import gate
    from .audit_bundle import _run_identity

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    head, run = _run_identity()
    audits = tuple((item.path, item.theorem, item.log) for item in gate.AUDITS)

    def verify_identity() -> None:
        if _run_identity() != (head, run):
            raise ValueError("Audit publication checkout identity changed")

    publish_artifacts(
        args.input_root,
        args.output_root,
        source_keys(gate.ROOT / "formal", tuple(item.path for item in gate.AUDITS)),
        axiom_keys(audits),
        head=head,
        run=run,
        verify_identity=verify_identity,
    )


if __name__ == "__main__":
    main()
