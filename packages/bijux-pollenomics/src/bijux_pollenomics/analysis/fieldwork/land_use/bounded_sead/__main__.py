"""Print the opt-in Sweden fieldwork bounded-SEAD sensitivity as JSON."""

import argparse
import json
from pathlib import Path

from .service import build_sensitivity


def main() -> None:
    """Read the declared repository and historical boundary authority."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--historical-boundary-root", type=Path, required=True)
    parser.add_argument(
        "--retained-bounded-product",
        type=Path,
        help="Use an explicitly supplied byte-identical historical bounded product.",
    )
    args = parser.parse_args()
    print(
        json.dumps(
            build_sensitivity(
                args.repository,
                historical_boundary_root=args.historical_boundary_root,
                retained_bounded_product=args.retained_bounded_product,
            ),
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
