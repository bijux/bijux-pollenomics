"""Check conditional contrast screens against one represented moment source."""

from __future__ import annotations

import csv
from decimal import Decimal
from fractions import Fraction
import hashlib
import io
import itertools
import json
import math
from pathlib import Path
import stat
import subprocess
import sys
from typing import Any

from ..abborrtjarnen_ppe_dependence.sources import require

RESULT = "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/result.json"
CONTRASTS = "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/contrasts.csv"
PROTOCOL = "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/protocol.json"
IDENTITIES = {
    RESULT: "af6d870767b5c393b6488242e4b966f7bbfa7a79e021ee8d70b0aaeda46981ac",
    CONTRASTS: "b3cd4a9220a81c15799a0b206bf07ddcd22d88e49b2e54bc00429af43e9568b3",
    PROTOCOL: "5fa0b5bba994e0886c0489e207578120a1c3e7fd6cbe649719a159ab492c4fdb",
}
TOLERANCE = Fraction(1, 10**12)
EVENT = "all_four_windows_defined_with_complete_five_taxon_members"


def _pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in items:
        require(key not in result, "Duplicate JSON key")
        result[key] = value
    return result


def _json(data: bytes) -> Any:
    return json.loads(data, parse_float=Decimal, object_pairs_hook=_pairs)


def _number(value: object) -> Fraction:
    require(type(value) in (int, Decimal, str), "Moment must be a finite number")
    try:
        number = Decimal(value)  # type: ignore[arg-type]
        require(number.is_finite(), "Moment must be a finite number")
        return Fraction(number)
    except (ValueError, ArithmeticError) as error:
        raise ValueError("Moment must be a finite number") from error


def _close(left: Fraction, right: Fraction) -> None:
    require(abs(left - right) <= TOLERANCE, "Moment source correspondence differs")


def _entry(
    mean: Fraction, variance: Fraction, floor: Fraction, baseline: Fraction
) -> dict[str, Any]:
    """Encode the conservative screens in exact common squared units."""
    magnitude = max(Fraction(), abs(mean) - TOLERANCE)
    upper_variance = variance + TOLERANCE
    lower_floor = max(Fraction(), floor - 2 * TOLERANCE)
    upper_baseline = baseline + TOLERANCE
    require(min(variance, floor, baseline) >= 0, "Negative represented variance")
    scale = math.lcm(
        *(
            x.denominator
            for x in (magnitude, upper_variance, lower_floor, upper_baseline)
        )
    )
    m = int(magnitude * scale)
    v, f, b = (
        int(x * scale * scale) for x in (upper_variance, lower_floor, upper_baseline)
    )
    return {
        "mean": m,
        "variance": v,
        "floor": f,
        "baseline": b,
        "tailFlag": m > 0 and 19 * v <= m * m,
        "floorFlag": b < 4 * f,
    }


def _prepare(
    result_bytes: bytes, csv_bytes: bytes, protocol_bytes: bytes
) -> list[dict[str, Any]]:
    """Reconcile one complete-event result, its axis and its 30 CSV contrasts."""
    result, protocol = _json(result_bytes), _json(protocol_bytes)
    require(
        result["schema_version"] == "abborrtjarnen-age-ppe-account.v1",
        "Result schema differs",
    )
    conditional = result["conditional_on_complete"]
    require(
        result["conditioning_event"] == EVENT
        and result["requested_draws"] == 32000
        and result["complete_draws"] == conditional["draws"] == 29332
        and result["undefined_draws"] == 2668
        and conditional["status"] == "conditional_on_complete",
        "Conditional population differs",
    )
    windows, taxa = protocol["window_ids"], protocol["taxon_axis"]
    require(
        len(windows) == 4
        and len(set(windows)) == 4
        and len(taxa) == 5
        and len(set(taxa)) == 5,
        "Protocol axis differs",
    )
    axis = result["component_axis"]
    native_ids = protocol["native_taxon_ids"]
    require(
        len(native_ids) == len(taxa) and len(set(native_ids)) == len(taxa),
        "Native taxon axis differs",
    )
    require(
        [(row["window_id"], row["taxon"], row["native_taxon_id"]) for row in axis]
        == [
            (window, taxon, native)
            for window in windows
            for taxon, native in zip(taxa, native_ids, strict=True)
        ],
        "Component axis differs",
    )
    index = {(row["window_id"], row["taxon"]): i for i, row in enumerate(axis)}
    means = [_number(x) for x in conditional["mean"]]
    matrices = conditional["covariance_components"]
    require(len(means) == len(axis) == 20, "Moment axis differs")
    for matrix_name in ("age", "count", "shared_ppe", "total"):
        require(
            len(matrices[matrix_name]) == 20
            and all(len(row) == 20 for row in matrices[matrix_name]),
            "Covariance axis differs",
        )
    reader = csv.DictReader(io.StringIO(csv_bytes.decode("utf-8"), newline=""))
    require(
        reader.fieldnames is not None
        and len(reader.fieldnames) == len(set(reader.fieldnames)),
        "Duplicate contrast columns",
    )
    saved = list(reader)
    require(
        len(saved) == len(conditional["contrasts"]) == 30, "Contrast population differs"
    )
    expected = {
        (a, b, taxon) for a, b in itertools.combinations(windows, 2) for taxon in taxa
    }
    csv_rows: dict[tuple[int, int, str], dict[str, str]] = {}
    for row in saved:
        key = (int(row["younger_window_id"]), int(row["older_window_id"]), row["taxon"])
        require(key in expected and key not in csv_rows, "Contrast identity differs")
        require(
            row["conditioning_event"] == EVENT
            and int(row["requested_draws"]) == 32000
            and int(row["complete_draws"]) == 29332,
            "CSV population differs",
        )
        csv_rows[key] = row
    entries = []
    seen = set()
    for row in conditional["contrasts"]:
        key = (row["younger_window_id"], row["older_window_id"], row["taxon"])
        require(
            key in expected
            and key not in seen
            and row["status"] == "conditional_on_complete",
            "Result contrast identity differs",
        )
        seen.add(key)
        i, j = index[(key[0], key[2])], index[(key[1], key[2])]
        mean = _number(row["mean_difference"])
        _close(mean, means[j] - means[i])
        _close(mean, _number(csv_rows[key]["mean_difference_older_minus_younger"]))
        components = {}
        for name in ("age", "count", "shared_ppe", "total"):
            value = _number(row["variance_components"][name])
            matrix = matrices[name]
            reconstructed = (
                _number(matrix[i][i])
                + _number(matrix[j][j])
                - _number(matrix[i][j])
                - _number(matrix[j][i])
            )
            _close(value, reconstructed)
            _close(value, _number(csv_rows[key][f"variance_{name}"]))
            require(value >= 0, "Negative represented variance")
            components[name] = value
        _close(
            components["total"],
            components["age"] + components["count"] + components["shared_ppe"],
        )
        standard_deviation = _number(row["standard_deviation"])
        require(standard_deviation >= 0, "Negative represented standard deviation")
        _close(standard_deviation, _number(csv_rows[key]["standard_deviation"]))
        _close(standard_deviation * standard_deviation, components["total"])
        certificate = _entry(
            mean,
            components["total"],
            components["age"] + components["shared_ppe"],
            components["total"],
        )
        bound = None
        if certificate["mean"] > 0:
            bound = {
                "numerator": certificate["variance"],
                "denominator": certificate["variance"] + certificate["mean"] ** 2,
            }
        entries.append(
            {
                "key": key,
                "direction": "unresolved"
                if certificate["mean"] == 0
                else "older_greater"
                if mean > 0
                else "older_less",
                "adverse_probability_bound": bound,
                "certificate": certificate,
            }
        )
    require(seen == expected == set(csv_rows), "Incomplete contrast roster")
    return entries


def _runtime_path() -> Path:
    """Identify the executing Python binary for the bounded check."""
    return Path(sys.executable)


def _snapshot(path: Path) -> tuple[Path, tuple[int, ...], str, bytes]:
    """Read a regular file and reject a generation change during the read."""
    resolved = path.resolve(strict=True)
    before = resolved.stat()
    require(stat.S_ISREG(before.st_mode), "Moment evidence is not a regular file")
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    before_identity = tuple(getattr(before, field) for field in fields)
    body = resolved.read_bytes()
    after = resolved.stat()
    require(
        before_identity == tuple(getattr(after, field) for field in fields)
        and len(body) == before.st_size,
        "Moment evidence changed while reading",
    )
    return resolved, before_identity, hashlib.sha256(body).hexdigest(), body


def verify(repository: Path, checker: Path) -> dict[str, Any]:
    """Bind pinned sources and executable identities around the finite checker.

    Endpoint identity checks are not an atomic snapshot and do not authenticate
    dynamic libraries or prove Python-to-Lean refinement.
    """
    root = repository.resolve(strict=True)
    source_paths = {name: root / name for name in IDENTITIES}
    snapshots = {name: _snapshot(path) for name, path in source_paths.items()}
    for name, digest in IDENTITIES.items():
        require(
            snapshots[name][0].is_relative_to(root) and snapshots[name][2] == digest,
            "Moment source identity differs",
        )
    checker_snapshot = _snapshot(checker)
    runtime = _runtime_path()
    runtime_snapshot = _snapshot(runtime)
    rows = _prepare(
        snapshots[RESULT][3], snapshots[CONTRASTS][3], snapshots[PROTOCOL][3]
    )
    process = subprocess.run(
        [str(checker_snapshot[0])],
        input=json.dumps([row["certificate"] for row in rows]),
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    require(
        process.returncode == 0 and process.stdout.strip() == "accepted",
        "Finite moment checker refused",
    )
    for name, path in source_paths.items():
        require(
            _snapshot(path) == snapshots[name], "Moment source changed during checking"
        )
    require(
        _snapshot(checker) == checker_snapshot, "Finite checker changed during checking"
    )
    require(
        _snapshot(runtime) == runtime_snapshot,
        "Python executable changed during checking",
    )
    return {
        "source_sha256": {name: snapshot[2] for name, snapshot in snapshots.items()},
        "checker_sha256": checker_snapshot[2],
        "python_executable_sha256": runtime_snapshot[2],
        "rows": rows,
    }
