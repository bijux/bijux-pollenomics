"""Check an explicit finite-universe cereal scenario against retained source rows."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
from typing import Any

from .sample_contributions import read_sedge_review


def check_finite_owner(
    repository: Path, *, owner: int, capacity: int, target: int, checker: Path
) -> dict[str, Any]:
    """Check a hypothetical universe; the capacity is not measured source evidence."""
    if (
        type(owner) is not int
        or owner <= 0
        or any(type(value) is not int or value < 0 for value in (capacity, target))
    ):
        raise ValueError(
            "Owner must be positive and finite counts nonnegative integers"
        )
    review = read_sedge_review(repository)
    samples = review["samples"]
    matches = [index for index, row in enumerate(samples) if row["sample_id"] == owner]
    if len(matches) != 1:
        raise ValueError("Exactly one retained sample owner is required")
    rows = [
        {
            "owner": row["sample_id"],
            "first": row["cereal_undifferentiated"]["count"],
            "second": row["cereal_type"]["count"],
            "lower": row["cereal_union_bounds"]["lower"],
            "upper": row["cereal_union_bounds"]["upper"],
        }
        for row in samples
    ]
    request = {
        "rows": rows,
        "disjoint": True,
        **review["cereal_union_bounds"],
        "finite_owner": {
            "row": matches[0],
            "owner": owner,
            "capacity": capacity,
            "target": target,
        },
    }
    response = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=15,
    )
    if (response.returncode, response.stdout) != (0, b"finite-owner-accepted\n"):
        raise ValueError("Finite owner union checker refused the scenario")
    return {
        "sample_id": owner,
        "source_sha256": review["source_sha256"],
        "cereal_undifferentiated_count": rows[matches[0]]["first"],
        "cereal_type_count": rows[matches[0]]["second"],
        "hypothetical_capacity": capacity,
        "target_union": target,
        "scope": "Conditional represented counts within a caller-declared finite universe; capacity and disjoint ownership are assumptions, not source observations.",
    }


def main() -> None:
    """Check one hypothetical finite cereal union from the command line."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--checker", type=Path, required=True)
    parser.add_argument("--owner", type=int, required=True)
    parser.add_argument("--capacity", type=int, required=True)
    parser.add_argument("--target", type=int, required=True)
    args = parser.parse_args()
    result = check_finite_owner(
        args.repository.resolve(),
        owner=args.owner,
        capacity=args.capacity,
        target=args.target,
        checker=args.checker.resolve(),
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
