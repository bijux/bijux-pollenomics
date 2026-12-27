"""Run the installed analytical report with explicit executed-source custody."""

from __future__ import annotations

import argparse
from pathlib import Path

from .publication import publish_report


def main() -> None:
    """Use installed resources by default, or enforce the declared checkout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(publish_report(args.output, repository=args.repository))


if __name__ == "__main__":
    main()
