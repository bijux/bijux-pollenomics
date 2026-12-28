"""Replay the retained Nordic study and check its captured baseline mixtures."""

from __future__ import annotations

import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
from typing import Any

from . import nordic_direct_study
from .represented_mixture import validate_tolerance
from .represented_mixture_account import check_captured_mixtures


def replay_and_check(
    repository: Path,
    output: Path,
    checker: Path,
    *,
    tolerance: Fraction,
    roundoff_checker: Path | None = None,
) -> dict[str, Any]:
    """Check captured contributors from a newly replayed, manifest-bound study.

    The source runner owns the expected population and retains its own artifacts.
    A successful account checks represented values; it does not authenticate the
    supplied checker, source acquisition, or ecological interpretation.
    """
    validate_tolerance(tolerance)
    checker = checker.resolve(strict=True)
    if not checker.is_file() or not os.access(checker, os.X_OK):
        raise ValueError("Represented mixture checker must be an executable file")
    if roundoff_checker is not None:
        roundoff_checker = roundoff_checker.resolve(strict=True)
        if not roundoff_checker.is_file() or not os.access(roundoff_checker, os.X_OK):
            raise ValueError("Observed roundoff checker must be an executable file")
    replay = nordic_direct_study.run(repository, output)
    manifest_sha256 = replay["published_sha256"]["manifest.json"]
    account = check_captured_mixtures(
        output,
        expected_manifest_sha256=manifest_sha256,
        expected_countries=nordic_direct_study.COUNTRIES,
        checker=checker,
        tolerance=tolerance,
        prepared_root=repository / replay["complete_stage_path"] / "workdir",
        include_roundoff=roundoff_checker is not None,
        roundoff_checker=roundoff_checker,
    )
    return {
        "schema_version": "nordic-captured-contributor-replay.v1",
        "replay": replay,
        "account": account,
        "scope": "Newly replayed represented baselines; source and checker custody remain separate.",
    }


def main(argv: list[str] | None = None) -> int:
    """Run a fresh source replay and print its contributor-check account."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--checker", required=True, type=Path)
    parser.add_argument("--tolerance", required=True, type=Fraction)
    parser.add_argument("--roundoff-checker", type=Path)
    args = parser.parse_args(argv)
    result = replay_and_check(
        args.repository,
        args.output,
        args.checker,
        tolerance=args.tolerance,
        roundoff_checker=args.roundoff_checker,
    )
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
