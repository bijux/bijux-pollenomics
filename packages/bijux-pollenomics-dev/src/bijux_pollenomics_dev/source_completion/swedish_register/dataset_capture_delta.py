"""Compare one captured Neotoma dataset with the retained source archive."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.production import (
    load_validated_neotoma_raw_archive,
)


def _canonical(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()


def _identity(value: object, name: str) -> int:
    if type(value) is not int or value <= 0:
        raise ValueError(f"Invalid {name}")
    return value


def _occurrences(value: object, name: str) -> Counter[bytes]:
    if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
        raise ValueError(f"Invalid {name} rows")
    return Counter(_canonical(item) for item in value)


def _dataset(
    record: dict[str, Any],
) -> tuple[tuple[int, int, int], dict[int, dict[str, Any]]]:
    site = record.get("site")
    if not isinstance(site, dict) or not isinstance(site.get("collectionunit"), dict):
        raise ValueError("Missing site or collection unit")
    unit = site["collectionunit"]
    dataset = unit.get("dataset")
    if not isinstance(dataset, dict) or not isinstance(dataset.get("samples"), list):
        raise ValueError("Missing dataset or sample population")
    owner = (
        _identity(site.get("siteid"), "site ID"),
        _identity(unit.get("collectionunitid"), "unit ID"),
        _identity(dataset.get("datasetid"), "dataset ID"),
    )
    samples: dict[int, dict[str, Any]] = {}
    for row in dataset["samples"]:
        if not isinstance(row, dict):
            raise ValueError("Invalid sample row")
        key = _identity(row.get("sampleid"), "sample ID")
        if key in samples:
            raise ValueError("Duplicate sample ID")
        _occurrences(row.get("ages"), "age")
        _occurrences(row.get("datum"), "datum")
        samples[key] = row
    return owner, samples


def compare_dataset_records(
    before: dict[str, Any], after: dict[str, Any]
) -> dict[str, Any]:
    """Compare sample memberships and payloads without inferring cause or rights."""
    before_owner, left = _dataset(before)
    after_owner, right = _dataset(after)
    if before_owner != after_owner:
        raise ValueError("Dataset owner differs across captures")
    old, new = set(left), set(right)
    age_changes, datum_changes, other_changes = [], [], []
    for sample_id in sorted(old & new):
        a, b = left[sample_id], right[sample_id]
        if _occurrences(a["ages"], "age") != _occurrences(b["ages"], "age"):
            age_changes.append(sample_id)
        if _occurrences(a["datum"], "datum") != _occurrences(b["datum"], "datum"):
            datum_changes.append(sample_id)
        a_other = {k: v for k, v in a.items() if k not in {"ages", "datum"}}
        b_other = {k: v for k, v in b.items() if k not in {"ages", "datum"}}
        if _canonical(a_other) != _canonical(b_other):
            other_changes.append(sample_id)
    return {
        "site_id": before_owner[0],
        "collection_unit_id": before_owner[1],
        "dataset_id": before_owner[2],
        "before_samples": len(old),
        "after_samples": len(new),
        "added_sample_ids": sorted(new - old),
        "withdrawn_sample_ids": sorted(old - new),
        "age_payload_changed_sample_ids": age_changes,
        "datum_payload_changed_sample_ids": datum_changes,
        "other_sample_payload_changed_ids": other_changes,
        "before_datum_occurrences": sum(
            sum(_occurrences(row["datum"], "datum").values()) for row in left.values()
        ),
        "after_datum_occurrences": sum(
            sum(_occurrences(row["datum"], "datum").values()) for row in right.values()
        ),
        "scope": "One dataset only; age and datum payload changes do not identify their causes or establish a taxonomy revision, admission, archive completeness, or reuse rights.",
    }


def compare_retained_capture(
    raw_archive: Path, capture_dir: Path, expected_manifest_sha256: str
) -> dict[str, Any]:
    """Validate raw archive and exact HTTP receipt before comparing one dataset."""
    receipt_raw = (capture_dir / "capture-manifest.json").read_bytes()
    if hashlib.sha256(receipt_raw).hexdigest() != expected_manifest_sha256:
        raise ValueError("Capture receipt digest differs")
    receipt = json.loads(receipt_raw)
    if receipt.get("schema_version") != "neotoma-single-dataset-http-capture.v1":
        raise ValueError("Unexpected capture receipt schema")
    records = [r for r in receipt["records"] if r.get("role") == "dataset_download"]
    if len(records) != 1:
        raise ValueError("Dataset download receipt is missing or ambiguous")
    capture = records[0]
    path = Path(capture["body_file"])
    if path.is_absolute() or len(path.parts) != 1 or path.name in {".", ".."}:
        raise ValueError("Invalid captured body path")
    body_path = capture_dir / path
    if body_path.is_symlink() or body_path.resolve().parent != capture_dir.resolve():
        raise ValueError("Captured body path escapes its source directory")
    body = body_path.read_bytes()
    body_sha = hashlib.sha256(body).hexdigest()
    if (
        capture.get("http_status") != 200
        or capture.get("body_complete") is not True
        or capture.get("retained_body_bytes") != len(body)
        or capture.get("retained_body_sha256") != body_sha
    ):
        raise ValueError("Captured body differs from receipt")
    document = json.loads(body)
    if (
        document.get("status") != "success"
        or not isinstance(document.get("data"), list)
        or len(document["data"]) != 1
    ):
        raise ValueError("Captured response is not one successful dataset")
    current = document["data"][0]
    owner, _ = _dataset(current)
    if (
        capture.get("requested_url")
        != f"https://api.neotomadb.org/v2.0/data/downloads/{owner[2]}"
    ):
        raise ValueError("Captured endpoint and dataset ID differ")
    archive_rows, snapshot = load_validated_neotoma_raw_archive(raw_archive)
    matches = []
    for row in archive_rows:
        site = row.get("site")
        if not isinstance(site, dict):
            continue
        unit = site.get("collectionunit")
        if not isinstance(unit, dict):
            continue
        dataset = unit.get("dataset")
        if isinstance(dataset, dict) and dataset.get("datasetid") == owner[2]:
            matches.append(row)
    if len(matches) != 1:
        raise ValueError("Dataset is missing or duplicated in retained archive")
    result = compare_dataset_records(matches[0], current)
    _, final_snapshot = load_validated_neotoma_raw_archive(raw_archive)
    if (
        final_snapshot != snapshot
        or (capture_dir / "capture-manifest.json").read_bytes() != receipt_raw
        or body_path.read_bytes() != body
    ):
        raise ValueError("Source inputs changed during comparison")
    result.update(
        before_source_snapshot=snapshot,
        capture_receipt_sha256=expected_manifest_sha256,
        capture_body_sha256=body_sha,
        capture_identity=receipt.get("capture_identity"),
    )
    return result
