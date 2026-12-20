"""Check a represented spatial fold witness and its quota-forced upper pair.

The compiled checker verifies the represented edge inequalities.  The caller
owns completeness of the graph, source identity, metric and quota premises.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import hashlib
import json
import math
from pathlib import Path
import subprocess
from typing import TypedDict


class Edge(TypedDict):
    """Represent one exact binary64 distance with the candidate fold labels."""

    left: int
    right: int
    leftFold: int
    rightFold: int
    distance: int


class Certificate(TypedDict):
    """A complete represented graph and a quota-forced pair in that graph."""

    edges: list[Edge]
    upper: Edge
    threshold: int


def certificate(
    sites: Sequence[str],
    folds: Mapping[str, int],
    distances: Mapping[tuple[str, str], float],
    protected: Sequence[str],
) -> tuple[Certificate, int]:
    """Construct exact integer distances and reject incomplete or aliased rosters.

    Protected sites must be distinct and occupy all three folds. The caller must
    independently establish that every admissible competing design has the same
    one-site-per-fold quota for this protected population.
    """
    names = sorted(sites)
    if len(names) > 128:
        raise ValueError("at most 128 sites are supported")
    if len(names) != len(set(names)) or set(names) != set(folds):
        raise ValueError("site and fold rosters must be identical and unique")
    if (
        len(protected) != 3
        or len(set(protected)) != 3
        or not set(protected) <= set(names)
    ):
        raise ValueError("three distinct protected sites are required")
    if any(
        type(folds[name]) is not int or folds[name] not in range(3) for name in names
    ):
        raise ValueError("each site must have a valid fold")
    if {folds[name] for name in protected} != {0, 1, 2}:
        raise ValueError("protected sites must occupy distinct folds")
    pairs = [
        (left, right)
        for index, left in enumerate(names)
        for right in names[index + 1 :]
    ]
    if set(distances) != set(pairs) or not pairs:
        raise ValueError("distances must cover each unordered pair exactly once")
    if any(
        type(distances[p]) is not float
        or not math.isfinite(distances[p])
        or distances[p] <= 0
        for p in pairs
    ):
        raise ValueError("represented distances must be finite and positive")
    ratios = {pair: distances[pair].as_integer_ratio() for pair in pairs}
    scale = max(denominator for _, denominator in ratios.values())
    indices = {name: index for index, name in enumerate(names)}
    edges: list[Edge] = [
        {
            "left": indices[left],
            "right": indices[right],
            "leftFold": folds[left],
            "rightFold": folds[right],
            "distance": ratios[left, right][0] * (scale // ratios[left, right][1]),
        }
        for left, right in pairs
    ]
    protected_indices = {indices[name] for name in protected}
    upper = min(
        (edge for edge in edges if {edge["left"], edge["right"]} <= protected_indices),
        key=lambda edge: edge["distance"],
    )
    return {"edges": edges, "upper": upper, "threshold": upper["distance"]}, scale


def checked_certificate(checker: Path, value: Certificate) -> None:
    """Run and identity-check the actual checker, using non-atomic endpoint reads."""
    executable = checker.resolve(strict=True)
    before = hashlib.sha256(executable.read_bytes()).digest()
    completed = subprocess.run(
        [str(executable)],
        input=json.dumps(value, separators=(",", ":")),
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    after = hashlib.sha256(executable.read_bytes()).digest()
    if (
        before != after
        or completed.returncode != 0
        or completed.stdout.strip() != "accepted"
    ):
        raise ValueError("spatial separation certificate was not accepted")
