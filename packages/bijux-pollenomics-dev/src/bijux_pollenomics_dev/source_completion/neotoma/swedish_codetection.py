"""Preserve sample-level native pollen witnesses for pooled Swedish bins."""

from collections import defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import subprocess
from typing import Any, cast

from bijux_pollenomics.collection.sources.neotoma import is_native_pollen
from bijux_pollenomics_dev.source_completion.nordic_direct_pollen import (
    SWEDISH_DATASETS,
    _swedish_sample_age_bin,
    _swedish_training,
)
from bijux_pollenomics_dev.source_completion.swedish_author_target_pollen import (
    NORDIC,
    RAW,
)

# Each record is a native sample ID and its literal reported taxon-ID/count cells.
Sample = tuple[int, tuple[tuple[int, int], ...]]


def classify_bin(samples: tuple[Sample, ...]) -> dict[str, Any]:
    """Enumerate positive pooled pairs and their reported same-sample witnesses.

    An absent cell is not a reported zero. An empty witness list means only
    that the represented source rows contain no joint positive observation.
    """
    sample_ids = [sample_id for sample_id, _ in samples]
    if any(type(value) is not int or value <= 0 for value in sample_ids) or len(
        sample_ids
    ) != len(set(sample_ids)):
        raise ValueError("Distinct positive native sample identities required")
    positive: list[dict[str, Any]] = []
    observations: list[dict[str, Any]] = []
    for sample_id, cells in samples:
        ids = [taxon for taxon, _ in cells]
        if len(ids) != len(set(ids)) or any(
            type(taxon) is not int or taxon <= 0 or type(count) is not int or count < 0
            for taxon, count in cells
        ):
            raise ValueError(
                "Distinct native taxon IDs and nonnegative counts required"
            )
        positive.append({"id": sample_id, "taxa": sorted(t for t, n in cells if n > 0)})
        observations.append(
            {
                "sample_id": sample_id,
                "reported_cells": [{"taxon_id": t, "count": n} for t, n in cells],
            }
        )
    pooled = sorted({taxon for sample in positive for taxon in sample["taxa"]})
    rows = [
        {
            "left": left,
            "right": right,
            "witnesses": [
                sample["id"]
                for sample in positive
                if left in sample["taxa"] and right in sample["taxa"]
            ],
        }
        for left, right in combinations(pooled, 2)
    ]
    return {
        "taxa": pooled,
        "samples": positive,
        "rows": rows,
        "observations": observations,
    }


def _register_taxon(
    names: dict[int, str], aliases: dict[str, int], taxon: int, name: str
) -> None:
    """Refuse unqualified aliases rather than merging source concepts."""
    if (taxon in names and names[taxon] != name) or (
        name in aliases and aliases[name] != taxon
    ):
        raise ValueError("Ambiguous native taxon ID or reported name")
    names[taxon] = name
    aliases[name] = taxon


def source_report(
    repository: Path, checker: Path, *, completion_checker: Path | None = None
) -> dict[str, Any]:
    """Check native sample witnesses against the retained Swedish source cohort."""
    profiles, source_hashes = _swedish_training(repository / RAW)
    manifest_raw = (repository / NORDIC / "input-manifest.json").read_bytes()
    manifest = json.loads(manifest_raw)
    if source_hashes != manifest["swedish_source_sha256"]:
        raise ValueError("Swedish source bytes differ from retained input manifest")
    expected: dict[tuple[str, int], str] = {}
    for dataset, profile in profiles.items():
        for bin_id, cell in profile["bins"].items():
            for sample_id in cell["sample_ids"]:
                key = dataset, int(sample_id)
                if key in expected:
                    raise ValueError("Duplicate Swedish sample identity")
                expected[key] = bin_id
    grouped: dict[tuple[str, str], list[Sample]] = defaultdict(list)
    names: dict[int, str] = {}
    aliases: dict[str, int] = {}
    seen: set[tuple[str, int]] = set()
    global_samples: set[int] = set()
    for filename, digest in sorted(source_hashes.items()):
        raw = (repository / RAW / filename).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Swedish source bytes changed during reconstruction")
        for row in json.loads(raw)["rows"]:
            site = row["site"]
            dataset = str(site.get("dataset", {}).get("datasetid"))
            if dataset not in SWEDISH_DATASETS:
                continue
            for sample in site["collectionunit"]["dataset"]["samples"]:
                sample_id = sample["sampleid"]
                if type(sample_id) is not int or sample_id <= 0:
                    raise ValueError("Native sample identity differs")
                key = dataset, sample_id
                if key not in expected or key in seen or sample_id in global_samples:
                    raise ValueError("Swedish source sample roster differs")
                _, actual_bin = _swedish_sample_age_bin(sample, dataset)
                if actual_bin != expected[key]:
                    raise ValueError("Swedish sample bin identity differs")
                seen.add(key)
                global_samples.add(sample_id)
                cells = []
                for datum in sample.get("datum", []):
                    if datum.get("units") != "NISP" or not is_native_pollen(
                        datum.get("element"), datum.get("elementtype")
                    ):
                        continue
                    taxon, name, count = (
                        datum.get("taxonid"),
                        datum.get("variablename"),
                        datum.get("value"),
                    )
                    if (
                        type(taxon) is not int
                        or taxon <= 0
                        or not isinstance(name, str)
                        or not name.strip()
                        or type(count) is not int
                        or count < 0
                    ):
                        raise ValueError("Invalid native pollen identity or count")
                    _register_taxon(names, aliases, taxon, name)
                    cells.append((taxon, count))
                grouped[dataset, expected[key]].append((sample_id, tuple(cells)))
    if seen != set(expected):
        raise ValueError("Swedish source sample roster is incomplete")
    bins = []
    for (dataset, bin_id), samples in sorted(
        grouped.items(), key=lambda x: (x[0][0], int(x[0][1]))
    ):
        result = classify_bin(tuple(samples))
        bins.append({"dataset_id": dataset, "bin_id": int(bin_id), **result})
    request = {
        "bins": [
            {"taxa": b["taxa"], "samples": b["samples"], "rows": b["rows"]}
            for b in bins
        ]
    }
    response = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (response.returncode, response.stdout) != (0, b"codetection-accepted\n"):
        raise ValueError("Formal pollen co-detection checker refused")
    for bin_record in bins:
        for row in bin_record["rows"]:
            row["disposition"] = (
                "same-sample-reported"
                if row["witnesses"]
                else "pooled-without-reported-witness"
            )
    if completion_checker is not None:
        _check_missing_completions(bins, completion_checker)
    same = sum(bool(row["witnesses"]) for b in bins for row in b["rows"])
    pooled_only = sum(not row["witnesses"] for b in bins for row in b["rows"])
    return {
        "source_hashes": source_hashes,
        "input_manifest_sha256": sha256(manifest_raw).hexdigest(),
        "sample_count": len(seen),
        "bin_count": len(bins),
        "taxon_names": names,
        "same_sample_pairs": same,
        "pooled_without_reported_witness": pooled_only,
        "bins": bins,
        "completion_check": (
            "checked-represented-samples"
            if completion_checker is not None
            else "not-requested"
        ),
        "limitations": "Native IDs and names are source concepts, not species validation. Missing cells are not zeros; no reported joint witness is not ecological absence. Point ages and binning are source context, not a chronology posterior.",
    }


def _check_missing_completions(bins: list[dict[str, Any]], checker: Path) -> None:
    """Certify possible positive completions of the literal represented cells."""
    request_bins = []
    for bin_record in bins:
        samples = [
            {
                "id": sample["sample_id"],
                "cells": [
                    {"taxon": cell["taxon_id"], "positive": cell["count"] > 0}
                    for cell in sample["reported_cells"]
                ],
            }
            for sample in bin_record["observations"]
        ]
        lookup = [
            (
                sample["id"],
                {cell["taxon"]: cell["positive"] for cell in sample["cells"]},
            )
            for sample in samples
        ]
        rows = []
        for row in bin_record["rows"]:
            possible = [
                sample_id
                for sample_id, cells in lookup
                if cells.get(row["left"]) is not False
                and cells.get(row["right"]) is not False
            ]
            if not set(row["witnesses"]).issubset(possible):
                raise ValueError("Reported witness cannot be completed as positive")
            row["possible_witnesses"] = possible
            row["completion_status"] = (
                "reported"
                if row["witnesses"]
                else "possible"
                if possible
                else "ruled-out"
            )
            rows.append(
                {
                    "left": row["left"],
                    "right": row["right"],
                    "possibleWitnesses": possible,
                }
            )
        request_bins.append({"samples": samples, "rows": rows})
    response = subprocess.run(
        [str(checker)],
        input=json.dumps({"bins": request_bins}).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (response.returncode, response.stdout) != (0, b"completion-accepted\n"):
        raise ValueError("Formal missing-completion checker refused")


def _population_totals(bins: list[dict[str, Any]]) -> dict[str, int]:
    """Count distinct dataset-sample and dataset-bin-pair identities."""
    samples: set[tuple[str, int]] = set()
    pairs: dict[tuple[str, int, int, int], bool] = {}
    bin_ids: set[tuple[str, int]] = set()
    for bin_record in bins:
        dataset, bin_id = bin_record["dataset_id"], bin_record["bin_id"]
        identity = (dataset, bin_id)
        if identity in bin_ids:
            raise ValueError("Duplicate dataset and bin identity")
        bin_ids.add(identity)
        samples.update((dataset, row["id"]) for row in bin_record["samples"])
        for row in bin_record["rows"]:
            pair = (dataset, bin_id, row["left"], row["right"])
            if pair in pairs:
                raise ValueError("Duplicate dataset, bin and taxon pair identity")
            pairs[pair] = bool(row["witnesses"])
    return {
        "sample_count": len(samples),
        "bin_count": len(bin_ids),
        "same_sample_pairs": sum(pairs.values()),
        "pooled_without_reported_witness": sum(not value for value in pairs.values()),
    }


def select_report(
    report: dict[str, Any], *, dataset: str | None = None, bin_id: int | None = None
) -> dict[str, Any]:
    """Select from a source-checked report and reconcile both populations."""
    source_totals = _population_totals(report["bins"])
    if any(report[name] != value for name, value in source_totals.items()):
        raise ValueError("Source totals differ from source identities")
    selected = [
        row
        for row in report["bins"]
        if (dataset is None or row["dataset_id"] == dataset)
        and (bin_id is None or row["bin_id"] == bin_id)
    ]
    return {
        **report,
        **_population_totals(selected),
        "bins": selected,
        "selection": {"dataset_id": dataset, "bin_id": bin_id},
        "source_totals": source_totals,
        "population_scope": "Samples are distinct dataset and sample identities; pairs are distinct dataset, bin and taxon-pair identities.",
        "formal_scope": "The checker verifies the full source bins before selection; selected totals are reconciled by the host.",
    }


def _selected_bin(report: dict[str, Any], dataset: str, bin_id: int) -> dict[str, Any]:
    if (
        type(dataset) is not str
        or not dataset
        or dataset != dataset.strip()
        or type(bin_id) is not int
    ):
        raise ValueError("Exact dataset and integer bin identities are required")
    matching = [
        b
        for b in report["bins"]
        if type(b["dataset_id"]) is str
        and type(b["bin_id"]) is int
        and b["dataset_id"] == dataset
        and b["bin_id"] == bin_id
    ]
    if len(matching) != 1:
        raise ValueError("Exactly one dataset and bin identity is required")
    return cast(dict[str, Any], matching[0])


def checked_joint_witnesses(
    report: dict[str, Any],
    *,
    dataset: str,
    bin_id: int,
    taxa: tuple[int, int, int],
    checker: Path,
) -> dict[str, Any]:
    """Check one represented three-taxon query without enumerating all triples.

    The caller owns source custody for the supplied report. An empty witness
    list means only no reported same-sample positives among these samples.
    """
    if (
        len(taxa) != 3
        or any(type(value) is not int or value <= 0 for value in taxa)
        or len(set(taxa)) != 3
    ):
        raise ValueError("Three distinct positive native taxon identities required")
    bin_record = _selected_bin(report, dataset, bin_id)
    if any(taxon not in bin_record["taxa"] for taxon in taxa):
        raise ValueError("Each requested taxon must occur in the represented bin")
    witnesses = [
        sample["id"]
        for sample in bin_record["samples"]
        if all(taxon in sample["taxa"] for taxon in taxa)
    ]
    query = {"bin": 0, "taxa": list(taxa), "witnesses": witnesses}
    request = {
        "bins": [{key: bin_record[key] for key in ("taxa", "samples", "rows")}],
        "joint_queries": [query],
    }
    response = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (response.returncode, response.stdout) != (0, b"codetection-joint-accepted\n"):
        raise ValueError("Formal joint witness checker refused")
    return {
        "dataset_id": dataset,
        "bin_id": bin_id,
        "taxa": list(taxa),
        "witnesses": witnesses,
        "scope": "Reported positive cells among represented samples; missing cells and ecological absence are not resolved.",
    }


def checked_frequency_bounds(
    report: dict[str, Any],
    *,
    dataset: str,
    bin_id: int,
    taxa: tuple[int, int],
    checker: Path,
) -> dict[str, Any]:
    """Check per-pair bounds and compatible completions for the represented roster.

    The caller owns report custody. Completions are conditional possibilities,
    not observed zeros, probabilities or ecological absence.
    """
    if (
        len(taxa) != 2
        or any(type(t) is not int or t <= 0 for t in taxa)
        or taxa[0] >= taxa[1]
    ):
        raise ValueError("Two increasing positive native taxon identities are required")
    bin_record = _selected_bin(report, dataset, bin_id)
    matches = [
        row
        for row in bin_record["rows"]
        if type(row["left"]) is int
        and type(row["right"]) is int
        and (row["left"], row["right"]) == taxa
    ]
    if len(matches) != 1:
        raise ValueError("Exactly one represented taxon pair is required")
    observed = bin_record["observations"]
    positive = bin_record["samples"]
    if any(type(row["id"]) is not int or row["id"] <= 0 for row in positive) or any(
        type(row["sample_id"]) is not int or row["sample_id"] <= 0 for row in observed
    ):
        raise ValueError("Exact positive native sample identities required")
    if len({row["id"] for row in positive}) != len(positive):
        raise ValueError("Distinct native sample identities required")
    if [row["sample_id"] for row in observed] != [row["id"] for row in positive]:
        raise ValueError("Reported and positive sample rosters differ")
    samples = []
    low = []
    high = []
    for observation, sample in zip(observed, positive, strict=True):
        cells = observation["reported_cells"]
        if any(
            type(c["taxon_id"]) is not int
            or c["taxon_id"] <= 0
            or type(c["count"]) is not int
            or c["count"] < 0
            for c in cells
        ):
            raise ValueError("Invalid reported pollen cell")
        if any(type(taxon) is not int or taxon <= 0 for taxon in sample["taxa"]):
            raise ValueError("Exact positive native taxon identities required")
        ids = [c["taxon_id"] for c in cells]
        if (
            len(ids) != len(set(ids))
            or sorted(c["taxon_id"] for c in cells if c["count"] > 0) != sample["taxa"]
        ):
            raise ValueError("Reported and positive pollen cells differ")
        values = {c["taxon_id"]: c["count"] > 0 for c in cells}
        samples.append(
            {
                "id": observation["sample_id"],
                "cells": [
                    {"taxon": c["taxon_id"], "positive": c["count"] > 0} for c in cells
                ],
            }
        )
        low.append(
            {
                "id": sample["id"],
                "left": values.get(taxa[0], False),
                "right": values.get(taxa[1], False),
            }
        )
        high.append(
            {
                "id": sample["id"],
                "left": values.get(taxa[0], True),
                "right": values.get(taxa[1], True),
            }
        )
    minimum = sum(row["left"] and row["right"] for row in low)
    maximum = sum(row["left"] and row["right"] for row in high)
    possible = [row["id"] for row in high if row["left"] and row["right"]]
    request = {
        "bins": [
            {
                "samples": samples,
                "rows": [
                    {"left": taxa[0], "right": taxa[1], "possibleWitnesses": possible}
                ],
            }
        ],
        "frequency": {
            "bin": 0,
            "row": 0,
            "denominator": len(samples),
            "minimum": minimum,
            "maximum": maximum,
            "lowerCompletion": low,
            "upperCompletion": high,
        },
    }
    response = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (response.returncode, response.stdout) != (0, b"frequency-accepted\n"):
        raise ValueError("Formal frequency checker refused")
    return {
        "dataset_id": dataset,
        "bin_id": bin_id,
        "taxa": list(taxa),
        "denominator": len(samples),
        "minimum": minimum,
        "maximum": maximum,
        "lower_completion": low,
        "upper_completion": high,
        "scope": "Bounds and full-roster assignments are conditional missing-cell completions; they are not observed zeros, ecological absence or probabilities. Different pair queries need not share one completion.",
    }


def main() -> None:
    """Print checked source evidence, optionally selecting one dataset and bin."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--checker", type=Path, required=True)
    parser.add_argument("--completion-checker", type=Path)
    parser.add_argument("--dataset")
    parser.add_argument("--bin", type=int)
    parser.add_argument("--joint-taxa", nargs=3, type=int, metavar=("A", "B", "C"))
    parser.add_argument("--frequency-taxa", nargs=2, type=int, metavar=("A", "B"))
    parser.add_argument(
        "--model-weights", nargs=3, type=int, metavar=("TOTAL", "A", "B")
    )
    parser.add_argument("--model-draws", type=int)
    parser.add_argument("--model-samples", type=int)
    parser.add_argument("--model-checker", type=Path)
    args = parser.parse_args()
    if (args.joint_taxa is not None or args.frequency_taxa is not None) and (
        args.dataset is None or args.bin is None
    ):
        parser.error("Taxon queries require --dataset and --bin")
    if args.frequency_taxa is not None and args.completion_checker is None:
        parser.error("--frequency-taxa requires --completion-checker")
    model_fields = (
        args.model_weights,
        args.model_draws,
        args.model_samples,
        args.model_checker,
    )
    if any(value is not None for value in model_fields) and (
        any(value is None for value in model_fields) or args.frequency_taxa is None
    ):
        parser.error(
            "The declared model requires frequency taxa, weights, draws, samples and checker"
        )
    report = select_report(
        source_report(
            args.repository.resolve(),
            args.checker.resolve(),
            completion_checker=args.completion_checker.resolve()
            if args.completion_checker
            else None,
        ),
        dataset=args.dataset,
        bin_id=args.bin,
    )
    if args.joint_taxa is not None:
        assert args.dataset is not None and args.bin is not None
        report["joint_query"] = checked_joint_witnesses(
            report,
            dataset=args.dataset,
            bin_id=args.bin,
            taxa=(args.joint_taxa[0], args.joint_taxa[1], args.joint_taxa[2]),
            checker=args.checker.resolve(),
        )
    if args.frequency_taxa is not None:
        assert (
            args.dataset is not None
            and args.bin is not None
            and args.completion_checker is not None
        )
        report["frequency_query"] = checked_frequency_bounds(
            report,
            dataset=args.dataset,
            bin_id=args.bin,
            taxa=(args.frequency_taxa[0], args.frequency_taxa[1]),
            checker=args.completion_checker.resolve(),
        )
    if args.model_weights is not None:
        from .categorical_effort import checked_model

        assert (
            args.model_draws is not None
            and args.model_samples is not None
            and args.model_checker is not None
        )
        assert args.frequency_taxa is not None
        if args.model_samples != report["frequency_query"]["denominator"]:
            raise ValueError(
                "Declared model samples must match the represented sample roster"
            )
        report["hypothetical_model"] = {
            "taxa": list(args.frequency_taxa),
            **checked_model(
                total=args.model_weights[0],
                first=args.model_weights[1],
                second=args.model_weights[2],
                draws=args.model_draws,
                samples=args.model_samples,
                checker=args.model_checker.resolve(),
            ),
        }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
