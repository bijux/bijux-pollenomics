"""Check pinned HYDE country zero-support bounds against native scenario cells.

The checker proves arithmetic about nonnegative exact integer encodings supplied
by this consumer. Source custody, decimal encoding, ISO assignment and raster
parsing remain Python responsibilities; this does not authenticate a provider
or interpret the scenarios as uncertainty intervals.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from decimal import Decimal, InvalidOperation
import hashlib
from io import BytesIO, StringIO
import json
import math
from pathlib import Path
import subprocess
from zipfile import ZipFile

from .hyde_country_cropland import COUNTRIES, GENERAL, YEARS, _country_codes
from .hyde_country_grid_conservation import (
    CROP_MEMBER,
    ZIP_PATH,
    _header,
    _iso_positions,
    _require_unique_member,
)

SCENARIOS = ("lower", "base", "upper")
RETAINED_GRID_CSV_SHA256 = (
    "1e2da01a1fd2d2f4a2c2cdc1c652ed4ef9b0d2c00b0c2d9989c8db33c643b368"
)
RETAINED_GRID_REPORT_SHA256 = (
    "adee39b87859b3adac60c4f9c8a33d987c446950572f058b545ed1010c098628"
)


def _read_reference(
    report_path: Path, csv_path: Path
) -> tuple[dict[str, str], dict[tuple[str, int, str], dict[str, str]]]:
    report_bytes = report_path.read_bytes()
    if hashlib.sha256(report_bytes).hexdigest() != RETAINED_GRID_REPORT_SHA256:
        raise ValueError("retained HYDE grid conservation report identity differs")
    report = json.loads(report_bytes)
    data = csv_path.read_bytes()
    if hashlib.sha256(data).hexdigest() != RETAINED_GRID_CSV_SHA256:
        raise ValueError("retained HYDE grid conservation CSV identity differs")
    if report.get("schema_version") != "hyde-nordic-native-country-conservation.v1":
        raise ValueError("retained HYDE conservation report identity differs")
    inputs = report.get("inputs")
    if not isinstance(inputs, list):
        raise ValueError("retained HYDE input inventory differs")
    hashes: dict[str, str] = {}
    for item in inputs:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("path"), str)
            or not isinstance(item.get("sha256"), str)
        ):
            raise ValueError("retained HYDE input identity is malformed")
        if item["path"] in hashes:
            raise ValueError("retained HYDE input identity is duplicated")
        hashes[item["path"]] = item["sha256"]
    rows = list(csv.DictReader(StringIO(data.decode("utf-8"))))
    indexed: dict[tuple[str, int, str], dict[str, str]] = {}
    for row in rows:
        try:
            key = (row["country"], int(row["source_year_ce_label"]), row["scenario"])
        except (KeyError, ValueError) as exc:
            raise ValueError("retained HYDE grid row identity differs") from exc
        if key in indexed:
            raise ValueError("retained HYDE grid row identity is duplicated")
        indexed[key] = row
    expected = {
        (country, year, scenario)
        for country in COUNTRIES
        for year in YEARS
        for scenario in SCENARIOS
    }
    if set(indexed) != expected:
        raise ValueError("retained HYDE grid roster differs")
    return hashes, indexed


def _source_bytes(root: Path, path: str, hashes: dict[str, str]) -> bytes:
    source = root / path
    if source.is_symlink() or not source.is_file():
        raise ValueError("HYDE source input must be a regular file")
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != hashes.get(path):
        raise ValueError(f"HYDE source input hash differs: {path}")
    return data


def _exact_values(
    tokens: tuple[bytes, bytes, bytes],
) -> tuple[Decimal, Decimal, Decimal]:
    try:
        values = tuple(Decimal(token.decode("ascii")) for token in tokens)
    except (InvalidOperation, UnicodeDecodeError) as exc:
        raise ValueError("HYDE cell is not an exact decimal") from exc
    for value in values:
        parts = value.as_tuple()
        exponent = parts.exponent
        if (
            not value.is_finite()
            or value < 0
            or len(parts.digits) > 100
            or not isinstance(exponent, int)
            or abs(exponent) > 100
        ):
            raise ValueError("HYDE cell is missing, negative, nonfinite or too large")
    return values  # type: ignore[return-value]


def _encode(values: tuple[Decimal, Decimal, Decimal]) -> dict[str, int]:
    ratios = [v.as_integer_ratio() for v in values]
    denominator = math.lcm(*(den for _, den in ratios))
    return dict(
        zip(
            ("l", "b", "u"),
            (num * (denominator // den) for num, den in ratios),
            strict=True,
        )
    )


def _check(checker: Path, request: dict[str, object]) -> None:
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(request, separators=(",", ":")) + "\n",
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    if result.returncode != 0 or result.stdout != "accepted\n" or result.stderr:
        raise ValueError("Lean HYDE scenario support check refused")


def analyze(
    source_root: Path, report_path: Path, csv_path: Path, checker: Path
) -> dict[str, object]:
    """Compute source-bound country-year support bounds and observed violations."""
    root = source_root.resolve()
    if checker.is_symlink() or not checker.is_file():
        raise ValueError("Lean checker must be a regular file")
    checker = checker.resolve(strict=True)
    checker_sha256 = hashlib.sha256(checker.read_bytes()).hexdigest()
    hashes, rows = _read_reference(report_path, csv_path)
    archive = _source_bytes(root, GENERAL, hashes)
    used_hashes = {GENERAL: hashes[GENERAL]}
    codes = _country_codes(archive)
    positions, cell_counts = _iso_positions(archive, codes)
    results: list[dict[str, object]] = []
    for year in YEARS:
        paths = [ZIP_PATH.format(scenario=s, year=year) for s in SCENARIOS]
        sources = [_source_bytes(root, path, hashes) for path in paths]
        used_hashes.update({path: hashes[path] for path in paths})
        member = CROP_MEMBER.format(year=year)
        for data in sources:
            _require_unique_member(data, member)
        with (
            ZipFile(BytesIO(sources[0])) as lower,
            ZipFile(BytesIO(sources[1])) as base,
            ZipFile(BytesIO(sources[2])) as upper,
        ):
            with (
                lower.open(member) as ls,
                base.open(member) as bs,
                upper.open(member) as us,
            ):
                streams = (ls, bs, us)
                for stream in streams:
                    _header(stream)
                counts = {country: Counter[str]() for country in COUNTRIES}
                points: dict[str, list[dict[str, int]]] = {
                    country: [] for country in COUNTRIES
                }
                for selected in positions:
                    lines = tuple(stream.readline().split() for stream in streams)
                    if any(len(line) != 4320 for line in lines):
                        raise ValueError("HYDE scenario grid row width differs")
                    for country, indices in selected.items():
                        for index in indices:
                            values = _exact_values(
                                (lines[0][index], lines[1][index], lines[2][index])
                            )
                            lower_value, base_value, upper_value = values
                            counts[country]["count"] += 1
                            for scenario, value in zip(SCENARIOS, values, strict=True):
                                counts[country][scenario] += int(value == 0)
                            counts[country]["violations"] += int(
                                lower_value > base_value or base_value > upper_value
                            )
                            points[country].append(_encode(values))
                if any(stream.read() for stream in streams):
                    raise ValueError("HYDE scenario grid has trailing rows")
        for country in COUNTRIES:
            found = counts[country]
            if found["count"] != cell_counts[country]:
                raise ValueError("HYDE ISO cell count differs")
            for scenario in SCENARIOS:
                row = rows[country, year, scenario]
                if (
                    row["hyde_iso_code"] != codes[country]
                    or int(row["iso_grid_cells"]) != found["count"]
                    or int(row["valid_cropland_cells"]) != found["count"]
                    or int(row["zero_cropland_cells"]) != found[scenario]
                ):
                    raise ValueError("retained HYDE country grid counts differ")
            country_totals = _exact_values(
                tuple(
                    rows[country, year, scenario]["source_country_cropland_km2"].encode(
                        "ascii"
                    )
                    for scenario in SCENARIOS
                )  # type: ignore[arg-type]
            )
            low, mid, high = (found[s] for s in SCENARIOS)
            lower_bound = max(0, mid - low, high - low, high - mid)
            request = {
                "points": points[country],
                "count": found["count"],
                "lowerZeros": low,
                "baseZeros": mid,
                "upperZeros": high,
                "violations": found["violations"],
                "lowerBound": lower_bound,
            }
            _check(checker, request)
            results.append(
                {
                    "country": country,
                    "year_ce_label": year,
                    "iso_cells": found["count"],
                    "source_country_totals_km2": dict(
                        zip(SCENARIOS, map(str, country_totals), strict=True)
                    ),
                    "country_totals_ordered": country_totals[0]
                    <= country_totals[1]
                    <= country_totals[2],
                    "zero_counts": dict(zip(SCENARIOS, (low, mid, high), strict=True)),
                    "zero_count_lower_bound": lower_bound,
                    "zero_count_posture": "ordering_impossible"
                    if lower_bound
                    else "inconclusive",
                    "observed_order_violations": found["violations"],
                    "cellwise_order_posture": "ordering_violated"
                    if found["violations"]
                    else "ordered_for_retained_cells",
                    "checker_request_sha256": hashlib.sha256(
                        (json.dumps(request, separators=(",", ":")) + "\n").encode()
                    ).hexdigest(),
                }
            )
    if hashlib.sha256(checker.read_bytes()).hexdigest() != checker_sha256:
        raise ValueError("Lean checker changed during analysis")
    return {
        "schema_version": "hyde-country-scenario-support.v1",
        "source_grid_csv_sha256": RETAINED_GRID_CSV_SHA256,
        "source_report_sha256": RETAINED_GRID_REPORT_SHA256,
        "source_archive_sha256": used_hashes,
        "checker_sha256": checker_sha256,
        "checker_custody": "The caller must supply a verified checker build; its digest alone does not authenticate it.",
        "scenarios": list(SCENARIOS),
        "country_total_basis": "Hash-pinned retained source-country totals; grid sums are not recomputed by this consumer.",
        "numeric_encoding": "Each decimal triple is scaled exactly to nonnegative integers using the least common multiple of its reduced denominators.",
        "rows": results,
        "rights": "Retained source declarations conflict between CC BY-NC 4.0 and CC BY 3.0; redistribution review remains pending.",
        "interpretation": "Exact retained native ISO cells and nonnegative cropland values; zero-count bound is sharp for possible 0/1 supports only. This is not evidence of a provider error, uncertainty interval, independent land-use truth, or validity of retained amounts.",
    }


def main() -> None:
    """Write a fresh source-bound HYDE scenario support report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--reference-report", type=Path, required=True)
    parser.add_argument("--reference-csv", type=Path, required=True)
    parser.add_argument("--checker", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = analyze(
        args.source_root, args.reference_report, args.reference_csv, args.checker
    )
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "report.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
