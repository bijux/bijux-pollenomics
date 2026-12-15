"""Print an authenticated, epoch-qualified Neotoma source comparison."""

import argparse
import json
from pathlib import Path

from bijux_pollenomics.collection.sources.neotoma.resource_catalogue import (
    compare_archive_versions,
)


def main() -> None:
    """Read one retained source pair and print the bounded comparison."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--dataset-id", required=True, type=int)
    parser.add_argument("--checker", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            compare_archive_versions(
                args.archive.resolve(),
                expected_manifest_sha256=args.manifest_sha256,
                dataset_id=args.dataset_id,
                checker=args.checker.resolve() if args.checker else None,
            ),
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
