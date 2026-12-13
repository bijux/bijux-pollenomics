"""Version resolver helpers."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import shutil
import sys
import tomllib
from typing import Any, cast

from packaging.version import InvalidVersion, Version

from bijux_pollenomics_dev.trusted_process import run_text


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Resolve a package version from pyproject metadata or package tags."
    )
    parser.add_argument("--pyproject", required=True, help="Path to pyproject.toml")
    parser.add_argument("--package-name", required=True, help="Package slug/tag prefix")
    return parser.parse_args()


def _pyproject_data(pyproject_path: Path) -> dict[str, object]:
    """Load and validate the pyproject table."""
    data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit(f"invalid pyproject table in {pyproject_path}")
    return cast(dict[str, object], data)


def _resolve_hatch_version(pyproject_path: Path) -> str | None:
    """Resolve the version through Hatch when the project is VCS-versioned."""
    result = run_text(
        [sys.executable, "-m", "hatch", "version"],
        capture_output=True,
        check=False,
        cwd=pyproject_path.parent,
    )
    if result.returncode != 0:
        return None
    version = result.stdout.strip()
    return version or None


def _tag_glob(pyproject: dict[str, object], package_name: str) -> str:
    """Infer the matching tag glob from Hatch version settings."""
    tool_table = cast(dict[str, Any], pyproject.get("tool", {}))
    hatch_table = cast(dict[str, Any], tool_table.get("hatch", {}))
    hatch_version = cast(dict[str, Any], hatch_table.get("version", {}))
    tag_pattern = hatch_version.get("tag-pattern")
    if isinstance(tag_pattern, str):
        marker = "(?P<version>"
        if tag_pattern.startswith("^") and marker in tag_pattern:
            prefix = tag_pattern[1:].split(marker, 1)[0]
            if prefix:
                return f"{prefix}*"
    return f"{package_name}/v*"


def _git_executable() -> str:
    """Resolve the git executable path for trusted subprocess calls."""
    resolved = shutil.which("git")
    if resolved is None:
        raise SystemExit("git executable not found")
    return resolved


def resolve_version(pyproject_path: Path, package_name: str) -> str:
    """Resolve the package version from static metadata, Hatch, or tags."""
    pyproject_path = pyproject_path.resolve()
    pyproject = _pyproject_data(pyproject_path)
    project = cast(dict[str, Any], pyproject.get("project", {}))
    version = project.get("version")
    if isinstance(version, str) and version:
        return version

    hatch_version = _resolve_hatch_version(pyproject_path)
    if hatch_version:
        return hatch_version

    git = _git_executable()
    root = run_text(
        [git, "rev-parse", "--show-toplevel"],
        cwd=pyproject_path.parent,
        capture_output=True,
        check=False,
    )
    if root.returncode != 0:
        return "0.0.0"
    try:
        relative = pyproject_path.relative_to(Path(root.stdout.strip()).resolve())
    except ValueError:
        return "0.0.0"
    revision = run_text(
        [git, "rev-parse", "--verify", "HEAD^{commit}"],
        cwd=pyproject_path.parent,
        capture_output=True,
        check=False,
    )
    if revision.returncode != 0:
        return "0.0.0"
    head = revision.stdout.strip()
    status = run_text(
        [git, "status", "--porcelain=v1", "--untracked-files=all"],
        cwd=pyproject_path.parent,
        capture_output=True,
        check=False,
    )
    if status.returncode != 0 or status.stdout:
        return "0.0.0"
    committed = run_text(
        [git, "rev-parse", f"{head}:{relative.as_posix()}"],
        cwd=pyproject_path.parent,
        capture_output=True,
        check=False,
    )
    actual = run_text(
        [git, "hash-object", str(pyproject_path)],
        cwd=pyproject_path.parent,
        capture_output=True,
        check=False,
    )
    if (
        committed.returncode != 0
        or actual.returncode != 0
        or committed.stdout.strip() != actual.stdout.strip()
    ):
        return "0.0.0"
    tag_process = run_text(
        [
            git,
            "tag",
            "--points-at",
            head,
            "--list",
            _tag_glob(pyproject, package_name),
        ],
        capture_output=True,
        check=False,
        cwd=pyproject_path.parent,
    )
    if tag_process.returncode != 0:
        return "0.0.0"
    final_revision = run_text(
        [git, "rev-parse", "--verify", "HEAD^{commit}"],
        cwd=pyproject_path.parent,
        capture_output=True,
        check=False,
    )
    final_metadata = run_text(
        [git, "hash-object", str(pyproject_path)],
        cwd=pyproject_path.parent,
        capture_output=True,
        check=False,
    )
    final_status = run_text(
        [git, "status", "--porcelain=v1", "--untracked-files=all"],
        cwd=pyproject_path.parent,
        capture_output=True,
        check=False,
    )
    if (
        final_revision.returncode != 0
        or final_revision.stdout.strip() != head
        or final_metadata.returncode != 0
        or final_metadata.stdout.strip() != committed.stdout.strip()
        or final_status.returncode != 0
        or final_status.stdout
    ):
        return "0.0.0"
    tool = cast(dict[str, Any], pyproject.get("tool", {}))
    hatch = cast(dict[str, Any], tool.get("hatch", {}))
    config = cast(dict[str, Any], hatch.get("version", {}))
    pattern = config.get(
        "tag-pattern", rf"^{re.escape(package_name)}/v(?P<version>.*)$"
    )
    if not isinstance(pattern, str):
        raise ValueError("invalid version tag pattern")
    versions: set[str] = set()
    for tag in tag_process.stdout.splitlines():
        match = re.fullmatch(pattern, tag.strip())
        if match is None or "version" not in match.groupdict():
            continue
        try:
            versions.add(str(Version(match.group("version"))))
        except InvalidVersion as error:
            raise ValueError(f"invalid version tag: {tag}") from error
    if len(versions) > 1:
        raise ValueError("multiple distinct version tags point at HEAD")
    if versions:
        return versions.pop()
    return "0.0.0"


def main() -> int:
    """Run the command-line entry point."""
    args = parse_args()
    print(resolve_version(Path(args.pyproject), args.package_name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
