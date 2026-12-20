"""Write an identified, conditional BÖKE resampling receipt."""

from __future__ import annotations

import argparse
from dataclasses import asdict, is_dataclass
from fractions import Fraction
import json
from pathlib import Path
from typing import Any

from .bokesjon import run_bokesjon


def _encode(value: Any) -> Any:
    if isinstance(value, Fraction):
        return {"numerator": value.numerator, "denominator": value.denominator}
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)
    raise TypeError("Unsupported receipt value")


def main() -> None:
    """Run the source-qualified consumer and write its finite draw receipt."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--replicates", type=int, required=True)
    parser.add_argument(
        "--owner-weight", action="append", default=None, metavar="OWNER=FRACTION"
    )
    args = parser.parse_args()
    weights = None
    if args.owner_weight is not None:
        try:
            weights = tuple(
                (owner, Fraction(value))
                for owner, value in (row.split("=", 1) for row in args.owner_weight)
            )
        except (ValueError, ZeroDivisionError) as error:
            parser.error(f"Invalid owner probability: {error}")
    result = run_bokesjon(
        args.repository,
        args.output,
        seed=args.seed,
        replicates=args.replicates,
        owner_weights=weights,
    )
    receipt = args.output / "resampling-receipt.json"
    receipt.write_text(
        json.dumps(result, default=_encode, sort_keys=True, indent=2, allow_nan=False)
        + "\n"
    )
    print(f"Resampling receipt written to {receipt}")


if __name__ == "__main__":
    main()
