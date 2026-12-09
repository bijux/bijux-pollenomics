"""Validate source-lock and report ownership using a bounded candidate overlay."""

from __future__ import annotations

from collections.abc import Callable
import json
from pathlib import Path
import runpy
import sys
from typing import cast


def main() -> None:
    """Run existing validators with candidate bytes for changed paths only."""
    primary, candidate = (Path(value).resolve() for value in sys.argv[1:3])
    changes = set(json.loads(sys.argv[3]))
    for package in (
        "bijux-pollenomics-lra",
        "bijux-pollenomics",
        "bijux-pollenomics-dev",
    ):
        sys.path.insert(0, str(primary / "packages" / package / "src"))
    verify = runpy.run_path(str(primary / "reports/verify.py"))["verify_source_lock"]
    namespace = verify.__globals__
    original_source = cast(Callable[[Path, str], Path], namespace["_source_file"])

    def candidate_source(root: Path, relative: str) -> Path:
        if relative in changes:
            return original_source(candidate, relative)
        return original_source(root, relative)

    namespace["_source_file"] = candidate_source
    lock_path = (
        candidate / "reports/source-lock.json"
        if "reports/source-lock.json" in changes
        else primary / "reports/source-lock.json"
    )
    result = verify(primary, json.loads(lock_path.read_bytes()))
    from bijux_pollenomics_dev.ci.report_rebuild.ownership import check_report_ownership

    owner_globals = check_report_ownership.__globals__
    original_owner = cast(
        Callable[[Path, str, str], Path], owner_globals["_regular_confined_file"]
    )

    def candidate_owner(root: Path, relative: str, label: str) -> Path:
        if relative in changes:
            return original_owner(candidate, relative, label)
        return original_owner(root, relative, label)

    owner_globals["_regular_confined_file"] = candidate_owner
    ownership = check_report_ownership(primary)
    print(
        f"Source lock: {result}; ownership: {ownership.path_count} paths, {ownership.owner_count} owners, {ownership.unresolved_path_count} unresolved"
    )


if __name__ == "__main__":
    main()
