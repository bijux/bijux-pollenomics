"""Materialize or verify the private Swedish receptor comparison."""

from __future__ import annotations

import argparse
from pathlib import Path

from bijux_pollenomics.evidence.source_custody import checked_directory

from .products import publish, verify


def main(argv: list[str] | None = None) -> int:
    """Select a new artifact directory or verify a prior immutable product."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--publication-bridge", type=Path, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", type=Path)
    args = parser.parse_args(argv)
    repository = checked_directory(args.repository.absolute())
    if args.output is not None:
        publish(repository, args.publication_bridge, args.output)
    else:
        verify(repository, args.publication_bridge, args.verify)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
