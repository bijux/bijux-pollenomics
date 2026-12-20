"""Run the conditional shared-productivity source and transport checks."""

from __future__ import annotations

import argparse
from dataclasses import asdict, is_dataclass
from fractions import Fraction
import json
from pathlib import Path
from typing import Any

from .qualified import inspect_qualified_source
from .source import PINS, inspect_source
from .transport import inspect_transport


def _encode(value: Any) -> Any:
    if isinstance(value, Fraction):
        return str(value)
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)
    raise TypeError("Output contains an unsupported value")


def main() -> None:
    """Print exact finite certificates without writing or republishing source files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--multiplier-checker", type=Path, required=True)
    parser.add_argument("--transport-checker", type=Path, required=True)
    parser.add_argument("--qualified-source-root", type=Path)
    args = parser.parse_args()
    source: dict[str, Any]
    if args.qualified_source_root is None:
        panels = inspect_source(args.repository, args.multiplier_checker)
        source = {"status": "retained-report-only", "sources": PINS, "panels": panels}
    else:
        source = {
            "status": "qualified-retained-account",
            "result": inspect_qualified_source(
                args.repository, args.qualified_source_root, args.multiplier_checker
            ),
        }
    output = {
        "source": source,
        "synthetic_transport": inspect_transport(
            args.repository, args.transport_checker
        ),
    }
    print(json.dumps(output, default=_encode, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
