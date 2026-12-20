"""Reconcile historical spatial score ranges against their original freeze."""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
from typing import Any, cast

from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)

from . import scoring, sources

REPORT = Path("reports/science/pollen-reconstruction/spatial-field-forward")
PREDICTION_SHA256 = "b9925425014270f53c8278c5e3690deff0a6d7f089d3e0f6cf11702b6f7319c9"
RESULT_SHA256 = "c02b2aee34eb2623ace446179df8e28801ab393b7b35559590a68989dac84319"
SCORES_SHA256 = "144ed988bc604c9eb8fe807aa6b2b80b198eb953dc54d2d8da7782982cd9965c"
PROTOCOL_SHA256 = "39d3bc46bfa42f06e157e4c8fe25a39299db290b49e1485093e3c398c99c620c"
ACCOUNT_SHA256 = "012b5fdaa1a918c8a88858ada5b8d1f2a09cd512cb3e27ef513aeb52cb063e69"


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _expect(condition: object, message: str) -> None:
    if not condition:
        raise ValueError("Historical spatial scores: " + message)


def _display_bounds(lower: float, upper: float, *, nonnegative: bool) -> list[float]:
    """Widen by a binary64 step so shortest decimal text remains outward."""
    low = math.nextafter(lower, -math.inf)
    if nonnegative:
        low = max(0.0, low)
    return [low, math.nextafter(upper, math.inf)]


def _decimal_mean(values: list[float]) -> Fraction:
    """Average the exact decimal numbers that the JSON and CSV emit."""
    return sum((Fraction(str(value)) for value in values), Fraction()) / len(values)


def _display_summary(
    summary: dict[str, Any], rows: list[dict[str, Any]]
) -> dict[str, Any]:
    """Widen aggregate endpoints and recompute zero-crossing dispositions."""
    families = {family["family"]: family for family in summary["families"]}
    for family in summary["families"]:
        if family["status"] != "complete_cohort":
            continue
        for row in family["places"]:
            selected = [
                value
                for value in rows
                if value["family"] == family["family"] and value["core"] == row["core"]
            ]
            _expect(len(selected) == 6, "displayed place roster differs")
            for name, endpoints in row["numerical_ranges"].items():
                exact_low = _decimal_mean(
                    [value["numerical_ranges"][name][0] for value in selected]
                )
                exact_high = _decimal_mean(
                    [value["numerical_ranges"][name][1] for value in selected]
                )
                row["numerical_ranges"][name] = _display_bounds(
                    min(endpoints[0], scoring._directed(exact_low, upper=False)),
                    max(endpoints[1], scoring._directed(exact_high, upper=True)),
                    nonnegative=True,
                )
        place_rows = [
            {**row["metrics"], "numerical_ranges": row["numerical_ranges"]}
            for row in family["places"]
        ]
        family["equal_place"] = scoring.averages(place_rows)
        for name, endpoints in family["equal_place"]["numerical_ranges"].items():
            exact_low = _decimal_mean(
                [value["numerical_ranges"][name][0] for value in family["places"]]
            )
            exact_high = _decimal_mean(
                [value["numerical_ranges"][name][1] for value in family["places"]]
            )
            family["equal_place"]["numerical_ranges"][name] = _display_bounds(
                min(endpoints[0], scoring._directed(exact_low, upper=False)),
                max(endpoints[1], scoring._directed(exact_high, upper=True)),
                nonnegative=True,
            )
    for pair in summary["pairwise"]:
        if pair["status"] != "matched_complete_cohort":
            continue
        first = families[pair["first_family"]]["equal_place"]
        second = families[pair["second_family"]]["equal_place"]
        for metric, detail in pair["metrics"].items():
            a = first["numerical_ranges"][metric]
            b = second["numerical_ranges"][metric]
            low, high = _display_bounds(
                scoring._directed(
                    Fraction(str(a[0])) - Fraction(str(b[1])), upper=False
                ),
                scoring._directed(
                    Fraction(str(a[1])) - Fraction(str(b[0])), upper=True
                ),
                nonnegative=False,
            )
            detail["numerical_difference_range"] = [low, high]
            if low <= 0 <= high:
                detail["resolution"] = "numerically_unresolved"
    return summary


def _runtime_paths(repository: Path) -> tuple[Path, ...]:
    """Identify the loaded scorer, source conventions and metric implementation."""
    prefix = Path(
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/spatial_field_forward"
    )
    names = (
        (Path(__file__), prefix / "score_correction.py"),
        (Path(scoring.__file__), prefix / "scoring.py"),
        (Path(sources.__file__), prefix / "sources.py"),
        (
            Path(cast(Any, scoring).hellinger_distance.__code__.co_filename),
            Path(
                "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/metrics.py"
            ),
        ),
        (
            Path(cast(Any, sources).read_bound.__code__.co_filename),
            prefix.parent / "swedish_static_basin/sources.py",
        ),
        (
            Path(cast(Any, sources).parameter_vectors.__code__.co_filename),
            prefix.parent / "landclim_parameters.py",
        ),
        (
            Path(cast(Any, sources).read_xlsx_sheet_rows.__code__.co_filename),
            Path(
                "packages/bijux-pollenomics/src/bijux_pollenomics/collection/intake/workbooks.py"
            ),
        ),
    )
    paths = []
    for actual, relative in names:
        expected = (repository / relative).resolve()
        _expect(
            actual.resolve() == expected, "loaded owner belongs to another checkout"
        )
        paths.append(expected)
    return tuple(paths)


def _match_row(
    row: dict[str, str],
    original: dict[str, Any],
    cores: dict[str, Any],
    *,
    historical_ranges: bool = True,
) -> None:
    """Check every identity, retained point and old range before replacement."""
    _expect(row["status"] == original["status"] == "scored", "status differs")
    _expect(row["core"] == original["core"], "core differs")
    _expect(
        original["sample_ids"] == [int(x) for x in row["sample_ids"].split(";")],
        "sample support differs",
    )
    _expect(
        original["window"]
        == [int(row["window_younger_native_bp"]), int(row["window_older_native_bp"])],
        "window differs",
    )
    core = cores[row["core"]]
    _expect(
        int(row["dataset_id"]) == core["dataset_id"]
        and int(row["chronology_id"]) == core["chronology_id"],
        "dataset or chronology differs",
    )
    for field, vector in (
        ("predicted", "predicted_fraction"),
        ("observed", "observed_fraction"),
        ("signed_error", "signed_fraction_error"),
    ):
        for index, taxon in enumerate(sources.AXIS):
            _expect(
                float(row[field + "_" + taxon]) == original[vector][index],
                "point vector differs",
            )
    for metric, prefix in zip(scoring.METRICS, ("mae", "tv", "hellinger"), strict=True):
        _expect(float(row[metric]) == original[metric], "point score differs")
        if historical_ranges:
            _expect(
                [float(row[prefix + "_lower"]), float(row[prefix + "_upper"])]
                == original["numerical_ranges"][metric],
                "historical range differs",
            )


def reconcile(
    repository: Path, source_root: Path, prediction_path: Path, result_path: Path
) -> tuple[str, dict[str, Any]]:
    """Rescore authenticated historical input ranges; return only public columns.

    This is a non-atomic endpoint check. The caller must keep inputs and the
    loaded owner files stable throughout execution. The original packets are
    read locally and are not included in the returned table or summary.
    """
    repository = repository.resolve()
    paths = (
        prediction_path,
        result_path,
        repository / REPORT / "scores.csv",
        repository / REPORT / "protocol.json",
        repository / REPORT / "result.json",
        *_runtime_paths(repository),
    )
    snapshots = {path: path.read_bytes() for path in paths}
    for path, expected in zip(
        paths[:5],
        (
            PREDICTION_SHA256,
            RESULT_SHA256,
            SCORES_SHA256,
            PROTOCOL_SHA256,
            ACCOUNT_SHA256,
        ),
        strict=True,
    ):
        _expect(_digest(snapshots[path]) == expected, "input identity differs")
    historical = json.loads(snapshots[result_path])
    prediction = json.loads(snapshots[prediction_path])
    protocol = json.loads(snapshots[paths[3]])
    account = json.loads(snapshots[paths[4]])
    _expect(
        [(row["sha256"], row["bytes"]) for row in account["scientific_outputs"]]
        == [
            (PREDICTION_SHA256, len(snapshots[prediction_path])),
            (RESULT_SHA256, len(snapshots[result_path])),
        ],
        "retained source account differs",
    )
    _expect(
        prediction["source_commit"]
        == historical["source_commit"]
        == account["source_commit"]
        and prediction["input_sha256"] == historical["input_sha256"],
        "historical source epoch differs",
    )

    def check_sources() -> None:
        loaded = sources.load_sources(repository, source_root)
        _expect(
            loaded["input_sha256"] == historical["input_sha256"]
            and loaded["attribution"] == historical["source_attribution"]
            and loaded["policy_urls"] == historical["current_policy_urls"],
            "source inputs, attribution or policy differs",
        )

    check_sources()
    _expect(
        historical["prediction_file"]["sha256"] == PREDICTION_SHA256,
        "prediction receipt differs",
    )
    old_rows = list(
        csv.DictReader(io.StringIO(snapshots[paths[2]].decode("utf-8"), newline=""))
    )
    old = {(r["context_id"], r["family"]): r for r in historical["scores"]}
    _expect(
        len(old) == len(historical["scores"]) == len(old_rows) == 54,
        "historical roster differs",
    )
    cores = {c["id"]: c for c in protocol["cores"]}
    _expect(len(cores) == len(protocol["cores"]) == 3, "core roster differs")
    for row in old_rows:
        key = row["context_id"], row["family"]
        _expect(key in old, "unknown or duplicate historical row")
        _match_row(row, old.pop(key), cores)
    _expect(not old, "historical rows missing")
    result = scoring.score_frozen(prediction_path, historical["observations"])
    _expect(
        result["prediction_file"]["sha256"] == PREDICTION_SHA256,
        "scorer read different predictions",
    )
    corrected = {(r["context_id"], r["family"]): r for r in result["scores"]}
    _expect(len(corrected) == len(result["scores"]) == 54, "corrected roster differs")
    fields = list(old_rows[0])
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    displayed_rows = []
    for row in old_rows:
        key = row["context_id"], row["family"]
        _expect(key in corrected, "corrected row missing")
        current = corrected.pop(key)
        _expect(current["status"] == "scored", "corrected row refused")
        _match_row(row, current, cores, historical_ranges=False)
        for metric, prefix in zip(
            scoring.METRICS, ("mae", "tv", "hellinger"), strict=True
        ):
            point = float(row[metric])
            lower, upper = current["numerical_ranges"][metric]
            _expect(
                current[metric] == point and lower <= point <= upper,
                "corrected range or point differs",
            )
            displayed = _display_bounds(lower, upper, nonnegative=True)
            current["numerical_ranges"][metric] = displayed
            row[prefix + "_lower"], row[prefix + "_upper"] = map(repr, displayed)
        writer.writerow(row)
        displayed_rows.append(current)
    _expect(not corrected, "extra corrected rows")
    check_sources()
    _expect(
        all(path.read_bytes() == before for path, before in snapshots.items()),
        "source or owner changed during scoring",
    )
    table = output.getvalue()
    return table, {
        "schema_version": "spatial-historical-score-correction.v1",
        "prediction_sha256": PREDICTION_SHA256,
        "original_result_sha256": RESULT_SHA256,
        "historical_scores_sha256": SCORES_SHA256,
        "protocol_sha256": PROTOCOL_SHA256,
        "retained_account_sha256": ACCOUNT_SHA256,
        "historical_source_commit": historical["source_commit"],
        "source_input_sha256": historical["input_sha256"],
        "runtime_owner_sha256": {
            str(path.relative_to(repository)): _digest(snapshots[path])
            for path in paths[5:]
        },
        "corrected_scores_sha256": _digest(table.encode()),
        "contexts": 18,
        "rows": 54,
        "summaries": _display_summary(
            scoring.summarize(displayed_rows, sorted(cores)), displayed_rows
        ),
    }


def main() -> None:
    """Write only the corrected public-column table and summary under artifacts."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--prediction", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repository = args.repository.resolve()
    output = require_absent_artifact_output(repository, args.output)
    table, summary = reconcile(
        repository, args.source_root, args.prediction, args.result
    )
    output.mkdir()
    (output / "scores.csv").write_text(table, encoding="utf-8")
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
