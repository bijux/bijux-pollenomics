"""Produce or reopen the private four-site Swedish frozen-prediction scores."""

from __future__ import annotations

import argparse
from pathlib import Path

from bijux_pollenomics.evidence.source_custody import checked_directory

from .evaluation import publish, verify
from .sources import AuthorityInputs


def main(argv: list[str] | None = None) -> int:
    """Use explicit source evidence and one confined publication operation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    for name in ("policy", "capture", "responses", "doi-records"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument("--output", type=Path)
    operation.add_argument("--verify", type=Path)
    args = parser.parse_args(argv)
    repository = checked_directory(args.repository.absolute())
    authority = AuthorityInputs(
        args.policy, args.capture, args.responses, args.doi_records
    )
    if args.output is not None:
        publish(repository, authority, args.output)
    else:
        verify(repository, authority, args.verify)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
