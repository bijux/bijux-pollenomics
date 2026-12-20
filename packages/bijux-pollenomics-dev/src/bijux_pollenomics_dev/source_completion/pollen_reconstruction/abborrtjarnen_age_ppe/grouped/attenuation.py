"""Reconcile native and grouped conditional contrast attenuation."""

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

from ...abborrtjarnen_ppe_dependence.sources import require

ROOT = "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/"
IDENTITIES = {
    "result.json": "af6d870767b5c393b6488242e4b966f7bbfa7a79e021ee8d70b0aaeda46981ac",
    "contrasts.csv": "b3cd4a9220a81c15799a0b206bf07ddcd22d88e49b2e54bc00429af43e9568b3",
    "protocol.json": "5fa0b5bba994e0886c0489e207578120a1c3e7fd6cbe649719a159ab492c4fdb",
    "grouped/source-result.json": "af6d870767b5c393b6488242e4b966f7bbfa7a79e021ee8d70b0aaeda46981ac",
    "grouped/report.json": "34ffe7287d7240f233900c2d22502f6cfb8d1a1fc597fbc7719bb2716c4a356a",
    "grouped/contrasts.csv": "51e1a219b22c60aa307f60b354fa2967d1510a765b1ba72697fd7dcbb60c1332",
    "grouped/manifest.json": "0e89b3657adade079af1e37b77f69a3ced951582e0d753d4a4b406f54bae0fc0",
}
EVENT = "all_four_windows_defined_with_complete_five_taxon_members"
ALLOWANCE = Fraction(1, 10**12)
REQUESTED_GROUPS = frozenset(
    {
        frozenset({"Betula", "Pinus sylvestris"}),
        frozenset({"Cyperaceae", "Poaceae"}),
        frozenset({"Juniperus communis"}),
    }
)


def _pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in items:
        require(key not in out, "Duplicate JSON key")
        out[key] = value
    return out


def _json(body: bytes) -> Any:
    return json.loads(body, parse_float=Decimal, object_pairs_hook=_pairs)


def _decimal(value: object) -> Fraction:
    require(type(value) in (int, Decimal, str), "Invalid represented contrast")
    try:
        result = Decimal(value)  # type: ignore[arg-type]
        require(result.is_finite(), "Invalid represented contrast")
        return Fraction(result)
    except (ValueError, ArithmeticError) as error:
        raise ValueError("Invalid represented contrast") from error


def _csv(body: bytes) -> list[dict[str, str]]:
    reader = csv.DictReader(io.StringIO(body.decode("utf-8"), newline=""))
    require(
        reader.fieldnames is not None
        and len(reader.fieldnames) == len(set(reader.fieldnames)),
        "Duplicate table columns",
    )
    return list(reader)


def _partition(
    taxa: list[str], groups: list[dict[str, Any]]
) -> dict[str, tuple[str, ...]]:
    """Refuse duplicates, omissions and partitions other than the declared one."""
    require(len(taxa) == len(set(taxa)) == 5, "Native taxon axis differs")
    out: dict[str, tuple[str, ...]] = {}
    members: list[str] = []
    for group in groups:
        label = group["label"]
        values = tuple(group["members"])
        require(
            type(label) is str and label not in out and bool(values),
            "Group identity differs",
        )
        out[label] = values
        members.extend(values)
    require(
        len(members) == len(set(members)) and set(members) == set(taxa),
        "Partition is not exhaustive and disjoint",
    )
    require(
        frozenset(frozenset(v) for v in out.values()) == REQUESTED_GROUPS,
        "Partition differs from the stated grouping",
    )
    return out


def _interval(
    deltas: dict[str, Fraction], groups: dict[str, tuple[str, ...]], allowance: Fraction
) -> dict[str, Any]:
    """Enclose attenuation for independent declared input perturbations."""
    require(allowance >= 0, "Negative sensitivity allowance")
    if all(value == 0 for value in deltas.values()) and allowance == 0:
        return {"status": "undefined_zero_change"}
    native_low = sum(
        (max(Fraction(), abs(value) - allowance) for value in deltas.values()),
        Fraction(),
    )
    native_high = sum((abs(value) + allowance for value in deltas.values()), Fraction())
    if native_low == 0:
        return {"status": "refused_uncertain_denominator"}
    grouped = [
        (sum((deltas[taxon] for taxon in members), Fraction()), len(members))
        for members in groups.values()
    ]
    grouped_low = sum(
        (max(Fraction(), abs(value) - size * allowance) for value, size in grouped),
        Fraction(),
    )
    grouped_high = sum(
        (abs(value) + size * allowance for value, size in grouped), Fraction()
    )
    return {
        "status": "bounded",
        "native": sum((abs(value) for value in deltas.values()), Fraction()),
        "grouped": sum((abs(value) for value, _ in grouped), Fraction()),
        "lower": max(Fraction(), 1 - grouped_high / native_low),
        "upper": min(Fraction(1), 1 - grouped_low / native_high),
    }


def _unique_maximum(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Refuse a winner if any competing attenuation range overlaps it."""
    require(
        bool(rows) and all(row["status"] == "bounded" for row in rows),
        "Attenuation denominator is unresolved",
    )
    best = max(rows, key=lambda row: row["lower"])
    require(
        all(row is best or best["lower"] > row["upper"] for row in rows),
        "Maximum attenuation is unresolved",
    )
    return best


def _prepare(
    data: dict[str, bytes],
) -> tuple[list[dict[str, Any]], list[dict[str, int]], dict[str, Any]]:
    require(
        data["result.json"] == data["grouped/source-result.json"],
        "Grouped source generation differs",
    )
    native, grouped, protocol, manifest = (
        _json(data[name])
        for name in (
            "result.json",
            "grouped/report.json",
            "protocol.json",
            "grouped/manifest.json",
        )
    )
    require(
        manifest["source_result_sha256"] == IDENTITIES["result.json"]
        and manifest["files"]["source-result.json"] == IDENTITIES["result.json"]
        and manifest["files"]["report.json"] == IDENTITIES["grouped/report.json"]
        and manifest["files"]["contrasts.csv"] == IDENTITIES["grouped/contrasts.csv"],
        "Grouped manifest identity differs",
    )
    require(
        native["schema_version"] == "abborrtjarnen-age-ppe-account.v1"
        and grouped["schema_version"] == "abborrtjarnen-grouped-conditional-moments.v1"
        and native["conditional_on_complete"]["status"] == "conditional_on_complete"
        and native["conditional_on_complete"]["draws"] == 29332
        and native["conditioning_event"] == grouped["conditioning_event"] == EVENT
        and native["complete_draws"] == grouped["complete_draws"] == 29332
        and native["requested_draws"] == grouped["requested_draws"] == 32000
        and native["undefined_draws"] == grouped["undefined_draws"] == 2668,
        "Conditional population differs",
    )
    windows, taxa = protocol["window_ids"], protocol["taxon_axis"]
    require(len(windows) == len(set(windows)) == 4, "Window axis differs")
    native_ids = protocol["native_taxon_ids"]
    require(
        len(native_ids) == len(set(native_ids)) == len(taxa),
        "Native taxon axis differs",
    )
    axis = native["component_axis"]
    require(
        [(row["window_id"], row["taxon"], row["native_taxon_id"]) for row in axis]
        == [
            (window, taxon, native_id)
            for window in windows
            for taxon, native_id in zip(taxa, native_ids, strict=True)
        ],
        "Native component axis differs",
    )
    means = [_decimal(value) for value in native["conditional_on_complete"]["mean"]]
    require(len(means) == len(axis) == 20, "Native mean axis differs")
    positions = {(row["window_id"], row["taxon"]): i for i, row in enumerate(axis)}
    groups = _partition(taxa, grouped["groups"])
    expected_native = {
        (a, b, taxon) for a, b in itertools.combinations(windows, 2) for taxon in taxa
    }
    expected_grouped = {
        (a, b, label) for a, b in itertools.combinations(windows, 2) for label in groups
    }
    native_rows: dict[tuple[int, int, str], Fraction] = {}
    for row in native["conditional_on_complete"]["contrasts"]:
        key = (row["younger_window_id"], row["older_window_id"], row["taxon"])
        require(
            key in expected_native
            and key not in native_rows
            and row["status"] == "conditional_on_complete",
            "Native contrast identity differs",
        )
        native_rows[key] = _decimal(row["mean_difference"])
        reconstructed = (
            means[positions[(key[1], key[2])]] - means[positions[(key[0], key[2])]]
        )
        require(
            abs(native_rows[key] - reconstructed) <= ALLOWANCE,
            "Native contrast differs from means",
        )
    native_csv = _csv(data["contrasts.csv"])
    seen: set[tuple[int, int, str]] = set()
    for row in native_csv:
        key = (int(row["younger_window_id"]), int(row["older_window_id"]), row["taxon"])
        require(
            key in native_rows
            and key not in seen
            and row["conditioning_event"] == EVENT
            and int(row["complete_draws"]) == 29332
            and int(row["requested_draws"]) == 32000,
            "Native table identity differs",
        )
        require(
            _decimal(row["mean_difference_older_minus_younger"]) == native_rows[key],
            "Native table value differs",
        )
        seen.add(key)
    require(
        set(native_rows) == seen == expected_native, "Native contrast roster differs"
    )
    grouped_rows: dict[tuple[int, int, str], Fraction] = {}
    for row in grouped["contrasts"]:
        key = (row["younger_window_id"], row["older_window_id"], row["group"])
        require(
            key in expected_grouped and key not in grouped_rows,
            "Grouped contrast identity differs",
        )
        grouped_rows[key] = _decimal(row["mean_difference_percentage_points"]) / 100
    seen.clear()
    for row in _csv(data["grouped/contrasts.csv"]):
        key = (int(row["younger_window_id"]), int(row["older_window_id"]), row["group"])
        require(
            key in grouped_rows
            and key not in seen
            and row["conditioning_event"] == EVENT
            and row["source_result_sha256"] == IDENTITIES["result.json"]
            and int(row["requested_draws"]) == 32000
            and int(row["complete_draws"]) == 29332
            and int(row["undefined_draws"]) == 2668,
            "Grouped table identity differs",
        )
        require(
            _decimal(row["mean_difference_percentage_points"]) / 100
            == grouped_rows[key],
            "Grouped table value differs",
        )
        seen.add(key)
    require(
        set(grouped_rows) == seen == expected_grouped, "Grouped contrast roster differs"
    )
    rows = []
    requests = []
    scale = math.lcm(*(value.denominator for value in native_rows.values()))
    for a, b in itertools.combinations(windows, 2):
        deltas = {taxon: native_rows[(a, b, taxon)] for taxon in taxa}
        for label, members in groups.items():
            expected_group = sum((deltas[taxon] for taxon in members), Fraction())
            require(
                abs(grouped_rows[(a, b, label)] - expected_group)
                <= len(members) * ALLOWANCE,
                "Grouped contrast disagrees with native members",
            )
            values = [int(deltas[taxon] * scale) for taxon in members]
            positive = sum(max(value, 0) for value in values)
            negative = sum(max(-value, 0) for value in values)
            requests.append(
                {
                    "positive": positive,
                    "negative": negative,
                    "signed": positive - negative,
                    "absolute": abs(positive - negative),
                    "cancellation": min(positive, negative),
                }
            )
        rows.append({"window": (a, b), **_interval(deltas, groups, ALLOWANCE)})
    return rows, requests, _unique_maximum(rows)


def _snapshot(path: Path) -> tuple[Path, tuple[int, ...], str, bytes]:
    resolved = path.resolve(strict=True)
    before = resolved.stat()
    require(stat.S_ISREG(before.st_mode), "Evidence is not a regular file")
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    identity = tuple(getattr(before, field) for field in fields)
    body = resolved.read_bytes()
    after = resolved.stat()
    require(
        identity == tuple(getattr(after, field) for field in fields)
        and len(body) == before.st_size,
        "Evidence changed while reading",
    )
    return resolved, identity, hashlib.sha256(body).hexdigest(), body


def verify(repository: Path, checker: Path) -> dict[str, Any]:
    """Recheck pinned source and executable endpoints around the proof checker."""
    root = repository.resolve(strict=True)
    source_paths = {name: root / ROOT / name for name in IDENTITIES}
    sources = {name: _snapshot(path) for name, path in source_paths.items()}
    for name, digest in IDENTITIES.items():
        require(
            sources[name][0].is_relative_to(root) and sources[name][2] == digest,
            "Source identity differs",
        )
    binary = _snapshot(checker)
    runtime = _snapshot(Path(sys.executable))
    rows, requests, maximum = _prepare(
        {name: source[3] for name, source in sources.items()}
    )
    process = subprocess.run(
        [str(binary[0])],
        input=json.dumps(requests),
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    decisions = json.loads(process.stdout)
    require(
        process.returncode == 0
        and type(decisions) is list
        and len(decisions) == len(requests)
        and all(type(value) is bool and value for value in decisions),
        "Cancellation checker refused",
    )
    for name, path in source_paths.items():
        require(_snapshot(path) == sources[name], "Source changed during checking")
    require(
        _snapshot(checker) == binary and _snapshot(Path(sys.executable)) == runtime,
        "Executable changed during checking",
    )
    return {
        "rows": rows,
        "maximum": maximum,
        "source_sha256": {name: value[2] for name, value in sources.items()},
        "checker_sha256": binary[2],
        "python_sha256": runtime[2],
    }
