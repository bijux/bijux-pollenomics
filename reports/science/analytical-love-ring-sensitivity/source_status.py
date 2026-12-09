"""Classify observed original LOVE cells using their first known stage."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path


def classify(inner: float, basin_diameter: float, mean: float | None) -> str:
    """Keep a strict basin exclusion distinct from an unknown numeric failure."""
    if not math.isfinite(inner) or not math.isfinite(basin_diameter):
        raise ValueError("geometry must be finite")
    if inner < 0 or basin_diameter <= 0:
        raise ValueError("geometry must be physically positive")
    if inner <= basin_diameter / 2:
        if mean is not None and math.isfinite(mean):
            raise ValueError("finite output contradicts the source basin mask")
        return "basin_mask"
    if mean is None or not math.isfinite(mean):
        return "nonfinite_unknown"
    return "finite_negative" if mean < 0 else "finite_nonnegative"


def summarize(path: Path) -> dict[str, dict[str, int]]:
    """Count observed stages in the two complete traced example matrices."""
    counts: dict[str, dict[str, int]] = {}
    keys: dict[str, set[tuple[int, str]]] = {}
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            scenario = row["scenario"]
            if scenario not in {"baseline", "zero_local_counts"}:
                raise ValueError("unknown scenario")
            key = (int(row["ring"]), row["taxon"])
            if (
                not 1 <= key[0] <= 10
                or not key[1]
                or key in keys.setdefault(scenario, set())
            ):
                raise ValueError("invalid or duplicate cell")
            keys[scenario].add(key)
            mean = float(row["mean"]) if row["mean"] else None
            status = classify(float(row["inner"]), float(row["basin_diameter"]), mean)
            by_status = counts.setdefault(scenario, {})
            by_status[status] = by_status.get(status, 0) + 1
    if set(keys) != {"baseline", "zero_local_counts"} or any(
        len(k) != 100 for k in keys.values()
    ):
        raise ValueError("incomplete cell matrix")
    if keys["baseline"] != keys["zero_local_counts"]:
        raise ValueError("scenario axes differ")
    return counts


def read_retained_trace(path: Path) -> dict[str, dict[str, int]]:
    """Admit only the captured R trace bound to the reported example."""
    if hashlib.sha256(path.read_bytes()).hexdigest() != (
        "67ee3cc858b18b5b5c5383b7a99a683d397e8886b521bb4ae92458f0767747b6"
    ):
        raise ValueError("trace identity differs")
    return summarize(path)


def main() -> None:
    """Read the retained trace and print its observed stage counts."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    print(json.dumps(read_retained_trace(args.trace), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
