"""Compare an independently pinned private review archive to actual source witnesses."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
import csv
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from bijux_pollenomics.core.filesystem import read_regular_file

MEMBERS = ("samples", "age-claims", "cereal-rows", "profile-windows", "pairs")


def read_reference(
    path: Path,
    expected_sha256: str,
    *,
    selected_columns: Mapping[str, tuple[str, ...]] | None = None,
) -> tuple[dict[str, list[dict[str, str]]], bytes]:
    """Read only named scientific members, never extract issue/backlog material."""
    captured = read_regular_file(path, max_bytes=256 * 1024 * 1024)
    if sha256(captured).hexdigest() != expected_sha256:
        raise ValueError("Historical witness archive differs from its declared pin")
    result = {}
    with ZipFile(io.BytesIO(captured)) as archive:
        names = archive.namelist()
        if (
            names.count("SHA256SUMS") != 1
            or archive.getinfo("SHA256SUMS").file_size > 2 * 1024 * 1024
        ):
            raise ValueError("Historical archive checksum inventory is ambiguous")
        entries = archive.read("SHA256SUMS").decode().splitlines()
        checksums = {line.split("  ", 1)[1]: line.split("  ", 1)[0] for line in entries}
        if len(checksums) != len(entries):
            raise ValueError("Historical archive checksum identities repeat")
        for member in MEMBERS:
            name = f"evidence/{member}.csv"
            if (
                names.count(name) != 1
                or archive.getinfo(name).file_size > 16 * 1024 * 1024
            ):
                raise ValueError(
                    "Historical scientific member is ambiguous or oversized"
                )
            raw = archive.read(name)
            if sha256(raw).hexdigest() != checksums.get(name):
                raise ValueError("Historical scientific member checksum differs")
            reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
            if selected_columns is None:
                result[member] = list(reader)
            else:
                columns = selected_columns.get(member)
                if (
                    not columns
                    or len(set(columns)) != len(columns)
                    or reader.fieldnames is None
                    or len(set(reader.fieldnames)) != len(reader.fieldnames)
                    or not set(columns) <= set(reader.fieldnames)
                ):
                    raise ValueError("Historical scientific columns are unavailable")
                result[member] = [
                    {column: row[column] for column in columns} for row in reader
                ]
    return result, captured


def _native(identifier: str) -> str:
    return identifier.rsplit(":", 1)[-1]


def _number(value: object) -> Decimal | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError("Historical numeric evidence cannot be Boolean")
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError("Historical numeric evidence is nonfinite")
    return result


def compare_reference(
    counts: dict[str, Any],
    review: dict[str, Any],
    reference: dict[str, list[dict[str, str]]],
) -> dict[str, Any]:
    """Challenge native owners, raw ordinals, all age occurrences and pair keys."""
    original_samples = {row["sample"]: row for row in reference["samples"]}
    actual_samples = {_native(row["sample_id"]): row for row in counts["samples"]}
    if (
        len(original_samples) != len(reference["samples"])
        or actual_samples.keys() != original_samples.keys()
    ):
        raise ValueError("Historical sample frame differs from the actual source")
    for sid, actual in actual_samples.items():
        expected = original_samples[sid]
        if any(
            _native(actual[key]) != expected[legacy]
            for key, legacy in (
                ("site_id", "site"),
                ("collection_unit_id", "unit"),
                ("dataset_id", "dataset"),
            )
        ):
            raise ValueError("Historical sample owner differs from the actual source")
        population = "SE" if actual["country_code"] == "SE" else "unresolved"
        if population != expected["population"]:
            raise ValueError("Historical source country assignment differs")
    actual_occurrences = {}
    for row in review["occurrences"]:
        locator = json.loads(row["native_source_locator"])
        key = _native(row["sample_id"]), locator["datum"] + 1
        if key in actual_occurrences:
            raise ValueError("Historical native occurrence position repeats")
        actual_occurrences[key] = (
            row["source_taxon_id"],
            row["source_reported_name"],
            row["historical_lookup"],
            row["historical_count"],
            int(locator["part"].removeprefix("part-").removesuffix(".json")),
        )
    expected_occurrences = {
        (row["sample"], int(row["datum_ordinal_1"])): (
            int(row["native_id"]),
            row["label"],
            row["lookup"],
            int(row["nisp"]),
            int(row["part"]),
        )
        for row in reference["cereal-rows"]
    }
    if (
        len(expected_occurrences) != len(reference["cereal-rows"])
        or actual_occurrences != expected_occurrences
    ):
        raise ValueError("Historical direct/unmatched native occurrence frame differs")
    actual_ages: Counter[tuple[object, ...]] = Counter()
    for row in review["source_age_rows"]:
        age = row.get("source_age") or {}
        actual_ages[
            (
                _native(row["sample_id"]),
                _number(age.get("chronologyid")),
                age.get("agetype") or None,
                _number(age.get("age")),
                _number(age.get("ageolder")),
                _number(age.get("ageyounger")),
            )
        ] += 1
    expected_ages = Counter(
        (
            row["sample"],
            _number(row["chronologyid"]),
            row["agetype"] or None,
            _number(row["age"]),
            _number(row["ageolder"]),
            _number(row["ageyounger"]),
        )
        for row in reference["age-claims"]
    )
    if actual_ages != expected_ages:
        raise ValueError("Historical age occurrences or missing-age frame differ")
    expected_windows = {
        (row["dataset"], row["chronology"], int(row["window"])): row
        for row in reference["profile-windows"]
    }
    actual_windows = {
        (_native(row["dataset_id"]), _native(row["chronology_id"]), row["window"]): row
        for row in review["profile_windows"]
    }
    if (
        len(expected_windows) != len(reference["profile-windows"])
        or actual_windows.keys() != expected_windows.keys()
    ):
        raise ValueError("Historical dataset/model/window frame differs")
    for window_key, actual in actual_windows.items():
        expected = expected_windows[window_key]
        if {_native(sid) for sid in actual["sample_ids"]} != set(
            expected["sample_ids"].split()
        ) or actual["direct_row_sum_nisp"] != int(expected["direct_nisp"]):
            raise ValueError("Historical sample-window ownership or direct sum differs")
    expected_pairs = {
        (row["dataset"], row["chronology"]): row for row in reference["pairs"]
    }
    actual_pairs = {
        (_native(row["dataset_id"]), _native(row["chronology_id"])): row
        for row in review["pairs"]
    }
    if (
        len(expected_pairs) != len(reference["pairs"])
        or actual_pairs.keys() != expected_pairs.keys()
    ):
        raise ValueError("Historical same-profile pair frame differs")
    for pair_key, actual in actual_pairs.items():
        expected = expected_pairs[pair_key]
        if _native(actual["site_id"]) != expected["site"] or actual[
            "pattern"
        ] != expected["pattern"].replace(" ", "_"):
            raise ValueError("Historical site endpoint pattern differs")
        for endpoint in ("older", "younger"):
            if {_native(sid) for sid in actual[endpoint]["positive_sample_ids"]} != set(
                expected[endpoint + "_witnesses"].split()
            ):
                raise ValueError("Historical endpoint sample witnesses differ")
    return {
        "status": "all_selected_native_scientific_witnesses_reproduced",
        "samples": len(actual_samples),
        "direct_and_unmatched_occurrences": len(actual_occurrences),
        "age_occurrences_including_unreported_placeholders": sum(actual_ages.values()),
        "profile_windows": len(actual_windows),
        "same_profile_pairs": len(actual_pairs),
        "counts": review["counts"],
        "scope": "private_historical_unreviewed_policy_reproduction_not_taxonomy_chronology_or_scientific_admission",
    }
