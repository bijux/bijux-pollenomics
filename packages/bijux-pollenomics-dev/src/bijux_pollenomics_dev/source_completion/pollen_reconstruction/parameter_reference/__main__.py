"""Publish or reopen a private, source-bound reference-conversion comparison."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ...publication.json_outputs import publish_json_outputs
from .covariance import compare_bussjosjon
from .historical import compare_historical
from .sources import read_transfer, regular_bytes


def main(argv: list[str] | None = None) -> int:
    """Read exact source editions and create or verify the complete comparison."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--table-a1", type=Path, required=True)
    parser.add_argument("--table-a2", type=Path, required=True)
    parser.add_argument("--hellman", type=Path, required=True)
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument(
        "--output", type=Path, help="New private file under repository artifacts/"
    )
    operation.add_argument(
        "--verify",
        type=Path,
        help="Reopen a private comparison under repository artifacts/",
    )
    args = parser.parse_args(argv)
    repository = args.repository.absolute()
    private_file = (args.output or args.verify).absolute()
    if (
        not private_file.is_relative_to(repository / "artifacts")
        or private_file.parent.resolve() != private_file.parent
    ):
        raise ValueError(
            "Reference comparison must stay under a real repository artifacts directory"
        )
    transfer = read_transfer(repository)
    report = {
        "schema_version": "swedish-ppe-reference-conversion.v1",
        "qualification_scope": "Private conditional analysis of one retained Swedish profile and a separate historical table correspondence.",
        "inputs": transfer.input_identity,
        "bussjosjon": compare_bussjosjon(transfer.case),
        "historical": compare_historical(
            args.table_a1.absolute(), args.table_a2.absolute(), args.hellman.absolute()
        ),
        "raw_source_redistribution_authorized": False,
    }
    if args.verify:
        body = (
            json.dumps(report, indent=2, allow_nan=False, sort_keys=True) + "\n"
        ).encode()
        if regular_bytes(private_file) != body:
            raise ValueError(
                "Saved reference conversion differs from the independently reopened evidence"
            )
    else:
        private_file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        publish_json_outputs([(private_file, report)])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
