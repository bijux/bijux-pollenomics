"""Evaluate a shared, switch-limited scenario history on retained HYDE totals."""

from __future__ import annotations

import argparse
from decimal import Decimal
import hashlib
from itertools import product
import json
import math
from pathlib import Path
import subprocess

from .hyde_trajectory_sensitivity import (
    COUNTRIES,
    SCENARIOS,
    SOURCE_SHA256,
    YEARS,
    _rows,
    _statistics,
)


def _dominates(left: tuple[int, ...], right: tuple[int, ...]) -> bool:
    return left != right and all(a >= b for a, b in zip(left, right, strict=True))


def analyze(source: Path, checker: Path, *, budget: int = 3) -> dict[str, object]:
    """Check a complete represented frontier for one hypothetical shared history."""
    if type(budget) is not int or not 0 <= budget <= 6:
        raise ValueError("Switch budget must be an integer from zero through six")
    indexed = _rows(source.read_bytes())
    if checker.is_symlink() or not checker.is_file():
        raise ValueError("Shared frontier checker must be a regular file")
    checker = checker.resolve(strict=True)
    checker_sha = hashlib.sha256(checker.read_bytes()).hexdigest()
    tables: list[list[list[Decimal]]] = [
        [[indexed[country, year, scenario] for scenario in SCENARIOS] for year in YEARS]
        for country in COUNTRIES
    ]
    encoded = []
    for table in tables:
        ratios = [[value.as_integer_ratio() for value in row] for row in table]
        scale = math.lcm(*(denominator for row in ratios for _, denominator in row))
        encoded.append(
            [
                [numerator * (scale // denominator) for numerator, denominator in row]
                for row in ratios
            ]
        )
    witnesses: dict[tuple[int, ...], tuple[int, ...]] = {}
    feasible = 0
    for path in product(range(3), repeat=7):
        switches = sum(a != b for a, b in zip(path, path[1:], strict=False))
        if switches <= budget:
            feasible += 1
            scores = tuple(_statistics(table, path)[1] for table in tables)
            witnesses.setdefault(scores, path)
    frontier = sorted(
        score
        for score in witnesses
        if not any(_dominates(other, score) for other in witnesses)
    )
    request = {
        "tables": encoded,
        "budget": budget,
        "claimed": [list(score) for score in frontier],
        "witnesses": [list(witnesses[score]) for score in frontier],
    }
    binding = {
        "source_sha256": SOURCE_SHA256,
        "country_iso_codes": COUNTRIES,
        "year_ce_labels": YEARS,
        "scenarios": SCENARIOS,
        "unit": "km2",
        "request": request,
    }
    binding_sha = hashlib.sha256(
        json.dumps(binding, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    response = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=30,
        check=False,
    )
    if (response.returncode, response.stdout) != (0, b"shared-frontier-accepted\n"):
        raise ValueError("Shared frontier checker refused the represented account")
    if hashlib.sha256(checker.read_bytes()).hexdigest() != checker_sha:
        raise ValueError("Shared frontier checker changed")
    return {
        "schema_version": "hyde-shared-scenario-frontier.v1",
        "source_sha256": SOURCE_SHA256,
        "checker_sha256": checker_sha,
        "countries": list(COUNTRIES),
        "country_iso_codes": dict(COUNTRIES),
        "encoded_request_sha256": binding_sha,
        "year_ce_labels": list(YEARS),
        "scenarios": list(SCENARIOS),
        "maximum_switches": budget,
        "feasible_histories": feasible,
        "distinct_score_vectors": len(witnesses),
        "frontier": [
            {
                "declines": list(score),
                "history": [SCENARIOS[index] for index in witnesses[score]],
            }
            for score in frontier
        ],
        "interpretation": "One shared hypothetical history; strict country decline counts are not probabilities or field validation.",
        "support_scope": "Only retained country totals are checked; raster cells and country masks are not compared or authenticated.",
        "rights": "Retained source declarations conflict between CC BY-NC 4.0 and CC BY 3.0; redistribution review remains pending.",
        "checker_custody": "The caller must supply a verified checker; its digest does not authenticate it.",
    }


def main() -> None:
    """Print a source-bound shared-history frontier."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--country-years", type=Path, required=True)
    parser.add_argument("--checker", type=Path, required=True)
    parser.add_argument("--budget", type=int, default=3)
    args = parser.parse_args()
    print(
        json.dumps(
            analyze(args.country_years, args.checker, budget=args.budget), indent=2
        )
    )


if __name__ == "__main__":
    main()
