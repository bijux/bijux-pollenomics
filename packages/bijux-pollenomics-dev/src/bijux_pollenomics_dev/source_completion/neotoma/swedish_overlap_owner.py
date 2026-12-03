"""Reproduce Swedish source-overlap leads from the retained local inputs."""

from __future__ import annotations

import argparse
import importlib
import os
from pathlib import Path

CORE = "bijux_pollenomics_dev.source_completion.swedish_pollen_overlap"
CORE_PATH = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_pollen_overlap.py"
)
SITES = Path("docs/report/pollen-reconstruction/swedish-native-sequences/sites.json")
LANDCLIM = Path("data/landclim/normalized/nordic_pollen_site_sequences.csv")


def run(repository: Path, output: Path) -> None:
    """Reproduce the local derivation without asserting input capture or rights."""
    repository = repository.resolve(strict=True)
    if output.is_symlink():
        raise ValueError("Absent repository artifact destination required")
    destination = output.resolve()
    artifacts = repository / "artifacts"
    if (
        destination == artifacts
        or not destination.is_relative_to(artifacts)
        or destination.exists()
    ):
        raise ValueError("Absent repository artifact destination required")
    module = importlib.import_module(CORE)
    if (
        module.__file__ is None
        or Path(module.__file__).resolve() != repository / CORE_PATH
    ):
        raise ValueError("Swedish overlap producer origin differs from repository")
    previous = Path.cwd()
    try:
        os.chdir(repository)
        module.build(SITES, LANDCLIM, destination)
    finally:
        os.chdir(previous)


def main() -> int:
    """Run the fixed local overlap derivation into an absent artifact directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    run(arguments.repository, arguments.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
