"""Print a checked represented Swedish ridge account."""

import argparse
import json
from pathlib import Path

from .source import source_report


def main() -> None:
    """Print the source-bound represented ridge certificate."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--checker", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(source_report(args.repository, args.checker.resolve()), indent=2))


if __name__ == "__main__":
    main()
