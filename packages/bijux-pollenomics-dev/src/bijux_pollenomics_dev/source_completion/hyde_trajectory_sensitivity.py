"""Distinguish retained HYDE trajectories from hypothetical scenario switches.

The checker proves an optimum over supplied exact integer rows. This consumer
owns the pinned CSV, exact decimal scaling, year axis, and interpretation; no
scenario probabilities, interpolation or provider-independence are implied.
"""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal, InvalidOperation
import hashlib
from io import StringIO
from itertools import product
import json
import math
from pathlib import Path
import subprocess

SCENARIOS = ("lower", "base", "upper")
COUNTRIES = {"DK": "208", "FI": "246", "NO": "578", "SE": "752"}
YEARS = (500, 1000, 1500, 1700, 1900, 2000, 2025)
SOURCE_SHA256 = "35f58799ee1a77e252f00d26543d5b04e710c51bdb595181bf02daa00dfbcd68"


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate checker response key")
        result[key] = value
    return result


def _rows(source: bytes) -> dict[tuple[str, int, str], Decimal]:
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("HYDE country trajectory source identity differs")
    indexed: dict[tuple[str, int, str], Decimal] = {}
    for row in csv.DictReader(StringIO(source.decode("utf-8"))):
        try:
            country, scenario = row["country"], row["scenario"]
            year = int(row["source_year_ce_label"])
            value = Decimal(row["cropland_km2"])
        except (KeyError, ValueError, InvalidOperation) as exc:
            raise ValueError("HYDE country trajectory row differs") from exc
        key = country, year, scenario
        if (
            key in indexed
            or country not in COUNTRIES
            or row["hyde_iso_code"] != COUNTRIES[country]
            or year not in YEARS
            or scenario not in SCENARIOS
        ):
            raise ValueError("HYDE country trajectory identity differs")
        parts = value.as_tuple()
        if (
            not value.is_finite()
            or value < 0
            or len(parts.digits) > 100
            or not isinstance(parts.exponent, int)
            or abs(parts.exponent) > 100
        ):
            raise ValueError("HYDE country trajectory total is invalid")
        indexed[key] = value
    if set(indexed) != {
        (country, year, scenario)
        for country in COUNTRIES
        for year in YEARS
        for scenario in SCENARIOS
    }:
        raise ValueError("HYDE country trajectory roster differs")
    return indexed


def _statistics(table: list[list[Decimal]], path: tuple[int, ...]) -> tuple[int, int]:
    return (
        sum(a != b for a, b in zip(path, path[1:], strict=False)),
        sum(table[i - 1][path[i - 1]] > table[i][path[i]] for i in range(1, len(path))),
    )


def analyze(source_path: Path, checker: Path) -> dict[str, object]:
    """Compare retained country trajectories with checked switch-limited paths."""
    source = source_path.read_bytes()
    indexed = _rows(source)
    if checker.is_symlink() or not checker.is_file():
        raise ValueError("Lean trajectory checker must be a regular file")
    checker = checker.resolve(strict=True)
    checker_sha = hashlib.sha256(checker.read_bytes()).hexdigest()
    summaries = []
    for country in COUNTRIES:
        table = [[indexed[country, y, s] for s in SCENARIOS] for y in YEARS]
        ratios = [[value.as_integer_ratio() for value in row] for row in table]
        scale = math.lcm(*(d for row in ratios for _, d in row))
        encoded = [[n * (scale // d) for n, d in row] for row in ratios]
        encoded_table = {
            "years": list(YEARS),
            "scenarios": list(SCENARIOS),
            "rows": encoded,
        }
        encoded_sha256 = hashlib.sha256(
            json.dumps(encoded_table, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        all_paths = [
            (path, *_statistics(table, path)) for path in product(range(3), repeat=7)
        ]
        if len(all_paths) != 2187:
            raise ValueError("HYDE trajectory path inventory differs")
        named = {
            scenario: _statistics(table, (index,) * 7)[1]
            for index, scenario in enumerate(SCENARIOS)
        }
        budgets = []
        for budget in range(7):
            endings = []
            maximum_falls = 0
            for scenario in range(3):
                request = {
                    "rows": [{"values": r} for r in reversed(encoded)],
                    "scenario": scenario,
                    "budget": budget,
                }
                proc = subprocess.run(
                    [str(checker)],
                    input=json.dumps(request, separators=(",", ":")) + "\n",
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=20,
                )
                if proc.returncode or proc.stderr:
                    raise ValueError("Lean HYDE trajectory checker refused")
                try:
                    value = json.loads(proc.stdout, object_pairs_hook=_unique_pairs)
                except ValueError as exc:
                    raise ValueError("Lean trajectory response is invalid") from exc
                if (
                    not isinstance(value, dict)
                    or set(value) != {"score", "trace"}
                    or type(value["score"]) is not int
                    or not isinstance(value["trace"], list)
                    or len(value["trace"]) != 7
                    or any(
                        type(s) is not int or s not in range(3) for s in value["trace"]
                    )
                ):
                    raise ValueError("Lean trajectory response is invalid")
                trace = tuple(reversed(value["trace"]))
                switches, falls = _statistics(table, trace)
                if (
                    trace[-1] != scenario
                    or switches > budget
                    or falls != value["score"]
                ):
                    raise ValueError("Lean traceback is not feasible")
                expected = max(
                    falls
                    for path, switches, falls in all_paths
                    if path[-1] == scenario and switches <= budget
                )
                if value["score"] != expected:
                    raise ValueError(
                        "Lean trajectory optimum disagrees with exhaustive paths"
                    )
                maximum_falls = max(maximum_falls, falls)
                endings.append(
                    {
                        "scenario": SCENARIOS[scenario],
                        "falls": falls,
                        "switches": switches,
                        "trace": [SCENARIOS[s] for s in trace],
                    }
                )
            budgets.append(
                {
                    "maximum_switches": budget,
                    "maximum_falls": maximum_falls,
                    "endings": endings,
                }
            )
        summaries.append(
            {
                "country": country,
                "integer_scale": str(scale),
                "encoded_table_sha256": encoded_sha256,
                "named_falls": named,
                "paths_enumerated": len(all_paths),
                "budgets": budgets,
            }
        )
    if hashlib.sha256(checker.read_bytes()).hexdigest() != checker_sha:
        raise ValueError("Lean trajectory checker changed")
    return {
        "schema_version": "hyde-country-trajectory-sensitivity.v1",
        "source_country_years_sha256": SOURCE_SHA256,
        "checker_sha256": checker_sha,
        "checker_custody": "The caller must supply a verified checker build; its digest alone does not authenticate it.",
        "year_ce_labels": list(YEARS),
        "scenarios": list(SCENARIOS),
        "countries": summaries,
        "interpretation": "Strict declines use only seven retained source-country totals. Switching scenarios is a hypothetical sensitivity operation; scenarios are not probabilities or interpolated paths. Values are modeled and do not establish field truth or independence.",
        "rights": "Retained source declarations conflict between CC BY-NC 4.0 and CC BY 3.0; redistribution review remains pending.",
    }


def main() -> None:
    """Write a trajectory sensitivity report from retained country totals."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--country-years", type=Path, required=True)
    parser.add_argument("--checker", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = analyze(args.country_years, args.checker)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
