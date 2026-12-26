"""Replay source-identified historical and current SVAR screening decisions."""

from __future__ import annotations

import argparse
from hashlib import sha256
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import tempfile
from typing import TypedDict

from bijux_pollenomics.analysis.fieldwork import candidate_accounting
from bijux_pollenomics.analysis.fieldwork.candidate_accounting import (
    read_screened_registry,
)
from bijux_pollenomics.collection.spatial import representative_points
from bijux_pollenomics.core.geospatial import geojson

from . import screening
from .screening import compare_screening

HISTORICAL_COMMIT = "297fee2b1e204b30868dddb8464e5e2887c10c56"
HISTORICAL_PACKAGE = "packages/bijux-pollenomics/src/bijux_pollenomics"
_MAX_ARCHIVE_BYTES = 20 * 1024 * 1024


class CodeIdentity(TypedDict):
    """Identity of one source file checked during a replay."""

    path: str
    bytes: int
    sha256: str


_HISTORICAL_READER = r"""
import json, sys
from bijux_pollenomics.analysis.lake_candidate_registry import _lake_rows
with open(sys.argv[1], encoding="utf-8") as source:
    features = json.load(source)["features"]
rows = []
for index, feature in enumerate(features):
    # The historical _load_features filters non-object entries before _lake_rows.
    result = _lake_rows([feature]) if isinstance(feature, dict) else []
    properties = feature.get("properties") if isinstance(feature, dict) else None
    properties = properties if isinstance(properties, dict) else {}
    identity = result[0]["lake_id"] if result else properties.get("sjoid") or properties.get("record_id")
    rows.append([index, identity, bool(result)])
json.dump(rows, sys.stdout, separators=(",", ":"))
"""


def _identity(path: Path) -> tuple[int, str]:
    digest = sha256()
    size = 0
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            size += len(chunk)
            digest.update(chunk)
    return size, digest.hexdigest()


def _extract_historical_package(repository: Path, destination: Path) -> Path:
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0")
    subprocess.run(
        [
            "git",
            "-C",
            str(repository),
            "merge-base",
            "--is-ancestor",
            HISTORICAL_COMMIT,
            "HEAD",
        ],
        check=True,
        env=env,
        stdout=subprocess.DEVNULL,
    )
    archive = subprocess.run(
        [
            "git",
            "-C",
            str(repository),
            "archive",
            HISTORICAL_COMMIT,
            HISTORICAL_PACKAGE,
        ],
        check=True,
        env=env,
        stdout=subprocess.PIPE,
    ).stdout
    if len(archive) > _MAX_ARCHIVE_BYTES:
        raise ValueError("Historical source archive exceeds the bounded size")
    with tarfile.open(fileobj=io.BytesIO(archive)) as stream:
        seen: set[PurePosixPath] = set()
        package = PurePosixPath(HISTORICAL_PACKAGE)
        for member in stream:
            path = PurePosixPath(member.name)
            if (
                path.is_absolute()
                or ".." in path.parts
                or not (
                    path.is_relative_to(package)
                    or (member.isdir() and package.is_relative_to(path))
                )
                or not (member.isfile() or member.isdir())
                or path in seen
                or member.size > _MAX_ARCHIVE_BYTES
            ):
                raise ValueError("Historical source archive member is invalid")
            seen.add(path)
            target = destination.joinpath(*path.parts)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                body = stream.extractfile(member)
                if body is None:
                    raise ValueError("Historical source archive member is unreadable")
                target.write_bytes(body.read())
    return destination / "packages/bijux-pollenomics/src"


def replay(repository: Path, source: Path, expected_sha256: str) -> dict[str, object]:
    """Reproduce the two screens, keeping source identifiers out of the result."""
    repository = repository.resolve(strict=True)
    source = source.resolve(strict=True)
    modules = {
        "screen_owner": candidate_accounting,
        "representative_points": representative_points,
        "geojson_parser": geojson,
        "comparison": screening,
        "replay": sys.modules[__name__],
    }
    code: dict[str, CodeIdentity] = {}
    for role, module in modules.items():
        filename = module.__file__
        if filename is None:
            raise ValueError("Comparison module has no source file")
        path = Path(filename).resolve(strict=True)
        if not path.is_relative_to(repository / "packages"):
            raise ValueError(
                "Comparison code was not loaded from the selected repository"
            )
        size, digest = _identity(path)
        code[role] = {
            "path": path.relative_to(repository).as_posix(),
            "bytes": size,
            "sha256": digest,
        }
    before = _identity(source)
    if before[1] != expected_sha256:
        raise ValueError("SVAR source differs from its declared identity")
    artifacts = repository / "artifacts"
    artifacts.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="svar-screen-source-", dir=artifacts
    ) as name:
        historic_source = _extract_historical_package(repository, Path(name))
        env = dict(
            os.environ, PYTHONPATH=str(historic_source), PYTHONDONTWRITEBYTECODE="1"
        )
        captured = subprocess.run(
            [sys.executable, "-c", _HISTORICAL_READER, str(source)],
            check=True,
            cwd=repository,
            env=env,
            stdout=subprocess.PIPE,
        ).stdout
        historical = json.loads(captured)
    selected, accounting = read_screened_registry(source)
    if accounting["registry_sha256"] != before[1] or _identity(source) != before:
        raise ValueError("SVAR source changed during comparison")
    for item in code.values():
        if _identity(repository / item["path"]) != (item["bytes"], item["sha256"]):
            raise ValueError("Comparison source code changed during replay")
    result = compare_screening(historical, selected, accounting)
    return {
        "schema_version": "svar-screen-population-comparison.v1",
        "source_sha256": before[1],
        "source_bytes": before[0],
        "historical_producer_commit": HISTORICAL_COMMIT,
        "current_source_files": code,
        "comparison": result,
        "historical_review_input_identified": False,
        "source_acquisition_or_redistribution_attested": False,
        "atomic_source_snapshot_attested": False,
        "executing_code_attested": False,
        "interpretation": (
            "The two producers were compared on the same identified normalized export. "
            "Agreement does not identify the historical review input, establish a "
            "national lake census, or authorize source redistribution."
        ),
    }


def main() -> None:
    """Write an aggregate comparison into a new local artifact."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to(
        args.repository.resolve() / "artifacts"
    ):
        raise ValueError("Comparison output must be in repository artifacts")
    report = replay(args.repository, args.source, args.source_sha256)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


if __name__ == "__main__":
    main()
