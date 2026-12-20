"""Run the bounded source-qualified REVEALS comparison on demand."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

from .grid512 import replay


def main() -> int:
    """Write a local comparison or report a named refusal."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--rscript", default="Rscript")
    args = parser.parse_args()
    try:
        report = replay(args.repository, args.source, args.output, rscript=args.rscript)
    except (
        ValueError,
        OSError,
        subprocess.TimeoutExpired,
        subprocess.CalledProcessError,
    ) as error:
        print(
            json.dumps(
                {
                    "status": "refused",
                    "reason": type(error).__name__,
                    "detail": str(error),
                }
            )
        )
        return 2
    print(
        json.dumps(
            {
                "status": "compared",
                "site_support": report["site_support"],
                "taxa": report["taxa"],
                "scope": report["scope"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
