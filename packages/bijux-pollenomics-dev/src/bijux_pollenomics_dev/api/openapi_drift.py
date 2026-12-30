"""Compare OpenAPI field ownership with an explicit Git baseline."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import sys
from typing import Any

from packaging.version import InvalidVersion, Version

from bijux_pollenomics_dev.trusted_process import TrustedCommandError, run_text

from .document import load_document

Schema = dict[str, Any]


def _mapping(value: object) -> Schema:
    return value if isinstance(value, dict) else {}


def _extract_fields(schema: Schema) -> set[tuple[str, str]]:
    schemas = _mapping(_mapping(schema.get("components")).get("schemas"))
    return {
        (name, prop)
        for name, payload in schemas.items()
        for prop in _mapping(_mapping(payload).get("properties"))
    }


def _advanced_version(current: Schema, previous: Schema) -> bool:
    new = _mapping(current.get("info")).get("version")
    old = _mapping(previous.get("info")).get("version")
    if not isinstance(new, str) or not isinstance(old, str):
        return False
    try:
        return Version(new) > Version(old)
    except InvalidVersion:
        return False


def _compare_schemas(repo_root: Path, git: str, base_ref: str) -> list[str]:
    def read_git(*args: str) -> str:
        return run_text(
            [git, "-C", str(repo_root), *args], check=True, capture_output=True
        ).stdout

    baseline = read_git(
        "rev-parse", "--verify", "--end-of-options", f"{base_ref}^{{commit}}"
    )
    baseline = baseline.strip()
    old_paths = {
        path
        for path in read_git(
            "ls-tree", "-r", "-z", "--name-only", baseline, "--", "apis"
        ).split("\0")
        if Path(path).match("apis/*/v1/schema.yaml")
    }
    new_paths = {
        path.relative_to(repo_root).as_posix()
        for path in (repo_root / "apis").glob("*/v1/schema.yaml")
    }
    failures = []
    for rel in sorted(old_paths | new_paths):
        if rel not in new_paths:
            failures.append(f"{rel}: baseline schema removed")
            continue
        try:
            current = load_document((repo_root / rel).read_text(encoding="utf-8"))
            if rel not in old_paths:
                continue
            previous = load_document(read_git("show", f"{baseline}:{rel}"))
        except (OSError, ValueError) as error:
            failures.append(f"{rel}: {error}")
            continue
        removed = _extract_fields(previous) - _extract_fields(current)
        if removed and not _advanced_version(current, previous):
            failures.append(f"{rel}: breaking change without version bump")
            failures.extend(
                f"{rel}: removed {name}.{prop}" for name, prop in sorted(removed)
            )
    return failures


def run(repo_root: Path, *, base_ref: str = "origin/main") -> int:
    """Check every baseline and current schema against a locally available commit."""
    git = shutil.which("git")
    if git is None:
        print("OpenAPI drift requires Git", file=sys.stderr)
        return 1
    try:
        failures = _compare_schemas(repo_root, git, base_ref)
    except (TrustedCommandError, OSError, ValueError) as error:
        print(
            f"Cannot compare OpenAPI against baseline {base_ref!r}: {error}",
            file=sys.stderr,
        )
        return 1
    if failures:
        print("Breaking OpenAPI changes detected:", file=sys.stderr)
        for failure in failures:
            print(f"- {failure}", file=sys.stderr)
        return 1
    return 0


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments for the OpenAPI drift check."""
    parser = argparse.ArgumentParser(
        description="Detect breaking OpenAPI changes without version bumps."
    )
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--base",
        default=os.environ.get("API_BASE_REVISION", "origin/main"),
        help="Locally available baseline commit (default: API_BASE_REVISION or origin/main)",
    )
    return parser.parse_args()


def main() -> int:
    """Execute the OpenAPI drift check against the requested base."""
    args = parse_args()
    return run(args.repo_root.resolve(), base_ref=args.base)


if __name__ == "__main__":
    sys.exit(main())
