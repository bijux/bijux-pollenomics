"""Print conditional exact parameter correspondence margins."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .margins import _number, assess


def main() -> None:
    """Run a fresh source-bound account with an optional represented tolerance."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--tolerance", default="0.00050001")
    args = parser.parse_args()
    print(
        json.dumps(assess(args.repository, tolerance=_number(args.tolerance)), indent=2)
    )


if __name__ == "__main__":
    main()
