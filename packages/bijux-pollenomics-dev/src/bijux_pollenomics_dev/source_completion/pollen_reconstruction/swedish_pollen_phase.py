"""Certify a common bin-origin sweep over the retained Swedish pollen roster."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.collection.sources.neotoma import (
    is_native_pollen,
    require_neotoma_point_age,
    validate_neotoma_selected_download,
)
from bijux_pollenomics_dev.source_completion import swedish_lake_trajectory
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_denominator_support import (
    source as source_owner,
)

RAW = "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json"
REPORT = "docs/report/countries/sweden/observed-pollen-trajectory/report.json"
SITES = {53995: (0, 28869, 39238, 38418), 54001: (1, 28872, 39241, 38422)}
TAXA = ("Alnus", "Plantago lanceolata")


def _rows(root: Path) -> tuple[list[dict[str, int]], dict[str, Any], dict[str, bytes]]:
    raw, decoded = source_owner._snapshot(root)
    exact = json.loads(raw[RAW], parse_float=Decimal)
    precise_rows = {
        row["site"]["dataset"]["datasetid"]: row
        for row in exact["rows"]
        if row["site"].get("dataset", {}).get("datasetid") in SITES
    }
    report = decoded[REPORT]
    prepared = {
        did: decoded[
            f"docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-{did}.json"
        ]
        for did in SITES
    }
    axis = tuple(prepared[53995]["bins"]["0"]["counts"])
    if len(axis) != 16 or len(set(axis)) != 16 or not set(TAXA) <= set(axis):
        raise ValueError("Shared source taxon axis differs")
    if any(tuple(prepared[did]["bins"]["0"]["counts"]) != axis for did in SITES):
        raise ValueError("Prepared source taxon axes differ")
    seen: set[int] = set()
    datasets: set[int] = set()
    samples: list[dict[str, int]] = []
    for row in decoded[RAW]["rows"]:
        site = row["site"]
        did = site.get("dataset", {}).get("datasetid")
        if did not in SITES:
            continue
        if type(did) is not int or did in datasets:
            raise ValueError("Source dataset identity is invalid or repeated")
        datasets.add(did)
        code, site_id, unit, chronology = SITES[did]
        validate_neotoma_selected_download(
            row,
            expected_dataset_id=did,
            expected_site_id=site_id,
            expected_collection_unit_id=unit,
            expected_dataset_type="pollen",
            expected_database="European Pollen Database",
        )
        p = prepared[did]
        if (p["dataset_id"], p["site_id"], p["chronology_id"]) != (
            str(did),
            str(site_id),
            str(chronology),
        ):
            raise ValueError("Prepared source owner differs")
        exact_samples = precise_rows[did]["site"]["collectionunit"]["dataset"][
            "samples"
        ]
        normal_samples = site["collectionunit"]["dataset"]["samples"]
        if len(exact_samples) != len(normal_samples):
            raise ValueError("Decimal and native sample rosters differ")
        unit_ids: set[int] = set()
        for sample, precise in zip(normal_samples, exact_samples, strict=True):
            owner, analysis_unit = sample.get("sampleid"), sample.get("analysisunitid")
            if (
                type(owner) is not int
                or owner <= 0
                or owner in seen
                or type(analysis_unit) is not int
                or analysis_unit <= 0
                or analysis_unit in unit_ids
                or precise.get("sampleid") != owner
                or precise.get("analysisunitid") != analysis_unit
            ):
                raise ValueError("Native sample identity is invalid or repeated")
            seen.add(owner)
            unit_ids.add(analysis_unit)
            ages, exact_ages = sample.get("ages"), precise.get("ages")
            if (
                not isinstance(ages, list)
                or len(ages) != 1
                or not isinstance(exact_ages, list)
                or len(exact_ages) != 1
                or not isinstance(ages[0], dict)
                or not isinstance(exact_ages[0], dict)
                or type(ages[0].get("chronologyid")) is not int
                or ages[0]["chronologyid"] != chronology
                or ages[0].get("agetype") != "Calibrated radiocarbon years BP"
                or ages[0].get("ageyounger") is not None
                or ages[0].get("ageolder") is not None
            ):
                raise ValueError("Native chronology or bounds differ")
            point = require_neotoma_point_age(
                ages[0].get("age"), allow_negative_bp=True
            )
            exact_age = exact_ages[0].get("age")
            if (
                not isinstance(exact_age, (int, Decimal))
                or isinstance(exact_age, bool)
                or Decimal(str(point)) != Decimal(exact_age)
            ):
                raise ValueError("Exact source age does not match the point-age reader")
            age = Fraction(exact_age) * 10
            if age.denominator != 1:
                raise ValueError("Source ages require a finer declared scale")
            counts: Counter[str] = Counter()
            labels: set[str] = set()
            for datum in sample["datum"]:
                if datum.get("units") != "NISP" or not is_native_pollen(
                    datum.get("element"), datum.get("elementtype")
                ):
                    continue
                name, value = datum.get("variablename"), datum.get("value")
                if (
                    type(name) is not str
                    or not name
                    or name in labels
                    or type(value) is not int
                    or value < 0
                ):
                    raise ValueError("Native pollen label is invalid or repeated")
                labels.add(name)
                counts[name] += value
            samples.append(
                {
                    "owner": owner,
                    "site": code,
                    "age": age.numerator,
                    "native": sum(counts.values()),
                    "panel": sum(counts[name] for name in axis),
                    "alnus": counts[TAXA[0]],
                    "plantago": counts[TAXA[1]],
                }
            )
    if datasets != set(SITES) or [
        sum(s["site"] == i for s in samples) for i in (0, 1)
    ] != [69, 52]:
        raise ValueError("Native Swedish sample roster differs")
    return samples, report, raw


def _totals(
    samples: list[dict[str, int]], bins: list[int], site: int, index: int
) -> dict[str, int]:
    values = [
        sample
        for sample, assigned in zip(samples, bins, strict=True)
        if sample["site"] == site and assigned == index
    ]
    return {
        "sample_count": len(values),
        **{
            key: sum(row[key] for row in values)
            for key in ("native", "panel", "alnus", "plantago")
        },
    }


def _classify(
    samples: list[dict[str, int]], bins: list[int], old: int, taxon: str, threshold: int
) -> str:
    pairs = [
        (_totals(samples, bins, site, old), _totals(samples, bins, site, old - 1))
        for site in (0, 1)
    ]
    if any(
        before["sample_count"] == 0 or after["sample_count"] == 0
        for before, after in pairs
    ):
        return "missing"
    if any(
        value == 0
        for before, after in pairs
        for value in (
            before["native"],
            before["panel"],
            after["native"],
            after["panel"],
        )
    ):
        return "zero_support"
    signs = []
    for before, after in pairs:
        for denominator in ("native", "panel"):
            diff = (
                after[taxon] * before[denominator] - before[taxon] * after[denominator]
            )
            limit = threshold * before[denominator] * after[denominator]
            signs.append(
                1 if 200 * diff >= limit else -1 if 200 * diff <= -limit else 0
            )
    if 0 in signs or signs[0] != signs[1] or signs[2] != signs[3]:
        return "weak"
    return ("+" if signs[0] == 1 else "-") + ("+" if signs[2] == 1 else "-")


def _statuses(samples: list[dict[str, int]], bins: list[int]) -> list[str]:
    return [
        _classify(samples, bins, old, taxon, threshold)
        for threshold in (1, 2)
        for old in range(12)
        for taxon in ("alnus", "plantago")
    ]


def inspect_source(repository: Path, checker: Path) -> dict[str, Any]:
    """Check every common shift in (−250,250] against both source denominators.

    Ages are exact source decimal tenths; their scientific correctness and
    unobserved age uncertainty are not established by this calculation.
    """
    root = repository.resolve()
    executable = checker.resolve(strict=True)
    if not executable.is_file():
        raise ValueError("Phase checker must resolve to a regular file")
    checker_digest = sha256(executable.read_bytes()).hexdigest()
    owner_path = Path(__file__).resolve()
    if not owner_path.is_relative_to(root):
        raise ValueError("Phase source owner is outside the selected repository")
    owner_digest = sha256(owner_path.read_bytes()).hexdigest()
    runtime = source_owner._runtime_sources(root)
    samples, report, before = _rows(root)
    if report.get("schema_version") != "swedish-two-lake-observed-pollen-trajectory.v1":
        raise ValueError("Trajectory report schema differs")
    expected_comparisons = [
        (old, old - 1, taxon, threshold)
        for threshold in ("0.005", "0.01")
        for old in range(12)
        for taxon in TAXA
    ]
    if any(
        type(row["older_bin_index"]) is not int
        or type(row["younger_bin_index"]) is not int
        for row in report["transitions"]
    ):
        raise ValueError("Trajectory comparison bin identities are invalid")
    actual_comparisons = [
        (
            row["older_bin_index"],
            row["younger_bin_index"],
            row["taxon"],
            str(row["minimum_change_fraction"]),
        )
        for row in report["transitions"]
    ]
    if actual_comparisons != expected_comparisons:
        raise ValueError("Trajectory comparison roster differs")
    zero_bins = [sample["age"] // 5000 for sample in samples]
    if any(type(window["bin_index"]) is not int for window in report["windows"]):
        raise ValueError("Trajectory window identities are invalid")
    windows = {window["bin_index"]: window for window in report["windows"]}
    if len(windows) != 13 or set(windows) != set(range(-1, 12)):
        raise ValueError("Trajectory window roster differs")
    for index, window in windows.items():
        for site, name in ((0, "BUS"), (1, "BOKE")):
            actual, expected = (
                _totals(samples, zero_bins, site, index),
                window["observations"][name],
            )
            if (
                actual["sample_count"] != expected["sample_count"]
                or actual["native"] != expected["all_native_nisp"]
                or actual["panel"] != expected["closed_16_nisp"]
                or actual["alnus"] != expected["taxa"][TAXA[0]]["count"]
                or actual["plantago"] != expected["taxa"][TAXA[1]]["count"]
            ):
                raise ValueError("Native samples and retained window differ")
    original = _statuses(samples, zero_bins)
    for row, code in zip(report["transitions"], original, strict=True):
        observations_old = windows[row["older_bin_index"]]["observations"]
        observations_new = windows[row["younger_bin_index"]]["observations"]
        maintained = swedish_lake_trajectory._pollen_status(
            observations_old,
            observations_new,
            row["taxon"],
            float(row["minimum_change_fraction"]),
        )
        classified = (
            "cannot_conclude_denominator_or_effect_threshold"
            if code in ("weak", "missing", "zero_support")
            else "descriptive_agreement"
            if code in ("++", "--")
            else "descriptive_contradiction"
        )
        if (
            maintained != row["pollen_site_direction_outcome"]
            or maintained != classified
        ):
            raise ValueError("Maintained trajectory decision differs")
    boundaries = sorted(
        {-2500, 2500} | {((sample["age"] + 2500) % 5000) - 2500 for sample in samples}
    )
    cells = []
    for lo, hi in zip(boundaries, boundaries[1:], strict=False):
        bins = [(sample["age"] - hi) // 5000 for sample in samples]
        cells.append(
            {"lo": lo, "hi": hi, "bins": bins, "statuses": _statuses(samples, bins)}
        )
    request = {"samples": samples, "cells": cells}
    process = subprocess.run(
        [str(executable)],
        input=json.dumps(request, separators=(",", ":")),
        text=True,
        capture_output=True,
        check=False,
        timeout=90,
    )
    if (process.returncode, process.stdout.strip()) != (
        0,
        "swedish-phase-partition-accepted",
    ):
        raise ValueError("Phase checker refused the represented partition")
    after, _ = source_owner._snapshot(root)
    if (
        after != before
        or source_owner._runtime_sources(root) != runtime
        or sha256(owner_path.read_bytes()).hexdigest() != owner_digest
        or sha256(executable.read_bytes()).hexdigest() != checker_digest
    ):
        raise ValueError("Source, runtime owner or checker changed during analysis")
    return {
        "source_sha256": dict(source_owner.PINS),
        "runtime_sha256": runtime,
        "phase_owner_sha256": owner_digest,
        "checker_sha256": checker_digest,
        "samples": samples,
        "cells": cells,
        "comparisons": expected_comparisons,
        "phase_scale_per_year": 10,
        "phase_domain": "(-250,250]",
        "baseline_statuses": original,
    }


def main() -> None:
    """Emit the source-bound common-phase account on demand."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--checker", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(inspect_source(args.repository, args.checker), indent=2))


if __name__ == "__main__":
    main()
