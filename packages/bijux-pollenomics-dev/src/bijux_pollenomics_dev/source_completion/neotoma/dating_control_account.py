"""Bind chronology-control dependence to the retained Swedish source cohort."""

from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import subprocess
from typing import Any

from . import dating_control_lineage as lineage

RAW = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads")
PROTOCOL = Path(
    "docs/report/pollen-reconstruction/swedish-native-chronology-contrast/source-files/protocol.json"
)
RESULT = Path(
    "docs/report/pollen-reconstruction/swedish-native-chronology-contrast/report.json"
)
ATTRIBUTION = Path(
    "docs/report/pollen-reconstruction/swedish-observed-common-panel/attribution.json"
)
OWNER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/neotoma/dating_control_account.py"
)
LINEAGE = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/neotoma/dating_control_lineage.py"
)


def _pin(root: Path, path: Path) -> str:
    """Bind a regular working file to the selected Git source blob."""
    file = root / path
    if file.is_symlink() or not file.is_file():
        raise ValueError(f"Required regular source missing: {path}")
    blob = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", f"HEAD:{path}"], text=True
    ).strip()
    body = file.read_bytes()
    actual = (
        subprocess.check_output(
            ["git", "-C", str(root), "hash-object", "--stdin"], input=body
        )
        .decode("ascii")
        .strip()
    )
    if blob != actual:
        raise ValueError(f"Working source differs from selected Git blob: {path}")
    return hashlib.sha256(body).hexdigest()


def review(root: Path) -> dict[str, Any]:
    """Trace paired chronology controls and preserve missing cross-model evidence."""
    root = root.resolve()
    if (
        Path(__file__).resolve() != (root / OWNER).resolve()
        or Path(lineage.__file__).resolve() != (root / LINEAGE).resolve()
    ):
        raise ValueError("Loaded chronology owner differs from selected checkout")
    fixed_paths = (PROTOCOL, RESULT, ATTRIBUTION, RAW / "manifest.json")
    pins = {str(path): _pin(root, path) for path in fixed_paths}
    metadata = {path: (root / path).read_bytes() for path in fixed_paths}
    if any(
        hashlib.sha256(body).hexdigest() != pins[str(path)]
        for path, body in metadata.items()
    ):
        raise ValueError("Source metadata changed before decoding")
    protocol = json.loads(metadata[PROTOCOL])
    retained = json.loads(metadata[RESULT])
    attribution = json.loads(metadata[ATTRIBUTION])
    manifest = json.loads(metadata[RAW / "manifest.json"])
    pairs = protocol["dataset_chronology_pairs"]
    if (
        len(pairs) != 5
        or len({item[0] for item in pairs}) != 5
        or any(item[1] == item[2] for item in pairs)
        or retained["pair_count"] != 5
    ):
        raise ValueError("Paired chronology roster changed")
    expected = {item[0]: (item[1], item[2]) for item in pairs}
    retained_pairs = {item["native_dataset_id"]: item for item in retained["pairs"]}
    if len(retained_pairs) != len(retained["pairs"]) or set(retained_pairs) != set(
        expected
    ):
        raise ValueError("Retained paired profiles differ from source protocol")
    credit_rows = [
        item
        for item in attribution["dataset_attribution_accounts"]
        if item["native_dataset_id"] in expected
    ]
    credits = {item["native_dataset_id"]: item for item in credit_rows}
    if (
        len(credit_rows) != len(expected)
        or len(credits) != len(expected)
        or set(credits) != set(expected)
    ):
        raise ValueError(
            "Source attribution missing or repeated for a selected dataset"
        )
    selected_parts = [
        part
        for part in manifest["parts"]
        if set(part["downloaded_dataset_ids"]) & set(expected)
    ]
    if any(Path(part["filename"]).name != part["filename"] for part in selected_parts):
        raise ValueError("Unsafe source part identity")
    if len({part["filename"] for part in selected_parts}) != len(selected_parts):
        raise ValueError("Repeated source part")
    pins.update(
        {
            str(RAW / part["filename"]): _pin(root, RAW / part["filename"])
            for part in selected_parts
        }
    )
    owner_pins = {
        str(path): hashlib.sha256((root / path).read_bytes()).hexdigest()
        for path in (OWNER, LINEAGE)
    }
    found: dict[int, dict[str, Any]] = {}
    global_assays: dict[int, set[int]] = defaultdict(set)
    distinct: dict[str, Any] | None = None
    for part in selected_parts:
        path = RAW / part["filename"]
        if Path(part["filename"]).name != part["filename"]:
            raise ValueError("Unsafe source part identity")
        raw_bytes = (root / path).read_bytes()
        if hashlib.sha256(raw_bytes).hexdigest() != pins[str(path)]:
            raise ValueError("Native source changed before decoding")
        for item in json.loads(raw_bytes)["rows"]:
            site = item["site"]
            dataset = site.get("dataset", {}).get("datasetid")
            if dataset not in expected:
                continue
            if dataset in found:
                raise ValueError("Duplicate native dataset owner")
            collection = site["collectionunit"]
            source_pair = retained_pairs[dataset]
            if (
                (
                    source_pair["reference_chronology_id"],
                    source_pair["alternative_chronology_id"],
                )
                != expected[dataset]
                or site["dataset"]["database"] != "European Pollen Database"
                or collection["dataset"]["datasetid"] != dataset
                or credits[dataset]["native_constituent_database"]
                != "European Pollen Database"
                or collection["collectionunitid"]
                != source_pair["native_collection_unit_id"]
                or len(collection["dataset"]["samples"])
                != source_pair["source_samples"]
            ):
                raise ValueError("Source sample owner differs from retained pair")
            profiles: dict[int, tuple[lineage.Control, ...]] = {}
            for entry in collection["chronologies"]:
                chronology = entry["chronology"]
                cid = chronology["chronologyid"]
                if cid not in expected[dataset]:
                    continue
                if (
                    cid in profiles
                    or chronology["chronology"]["modelagetype"]
                    != "Calibrated radiocarbon years BP"
                ):
                    raise ValueError("Duplicated or incompatible chronology")
                profiles[cid] = lineage.read_controls(chronology["chroncontrols"])
                for control in profiles[cid]:
                    if control.geochron_id is not None:
                        global_assays[control.geochron_id].add(dataset)
            if set(profiles) != set(expected[dataset]):
                raise ValueError("Native chronology pair not found")
            first, second = expected[dataset]
            paired = lineage.pair_controls(profiles[first], profiles[second])
            if dataset == 21790:
                one, two = lineage.distinct_documented_assays(profiles[first])
                distinct = {
                    "dataset_id": dataset,
                    "chronology_id": first,
                    "geochron_ids": [one.geochron_id, two.geochron_id],
                    "laboratory_ids": [one.laboratory, two.laboratory],
                    "dating_type": "Carbon-14",
                    "source_depths_differ": one.depth != two.depth,
                    "reported_ages_differ": one.age != two.age,
                    "material_documented_for_both": bool(one.material and two.material),
                    "independence_of_material_or_calibration": "not_established",
                }
            endpoints = [
                row
                for row in retained["window_rows"]
                if row["native_dataset_id"] == dataset and row["window_index"] in (0, 1)
            ]
            if (
                len(endpoints) != 2
                or any(
                    (row["reference_chronology_id"], row["alternative_chronology_id"])
                    != (first, second)
                    or row["native_collection_unit_id"]
                    != collection["collectionunitid"]
                    for row in endpoints
                )
                or {row["window_index"] for row in endpoints}
                != {
                    0,
                    1,
                }
            ):
                raise ValueError("Retained endpoint roster differs")
            found[dataset] = {
                "dataset_id": dataset,
                "site": source_pair["source_site_name"],
                "collection_unit_id": collection["collectionunitid"],
                "chronology_ids": [first, second],
                "dataset_doi": credits[dataset]["native_dataset_DOI_strings"],
                "investigators": [
                    x["contactname"]
                    for x in credits[dataset]["original_native_investigator_records"]
                ],
                "pair": paired,
                "endpoint_support": [
                    {
                        "younger_bp": row["younger_cal_bp"],
                        "older_bp_exclusive": row["older_cal_bp_exclusive"],
                        "status": row["status"],
                        "first_sample_count": row["reference_samples"],
                        "second_sample_count": row["alternative_samples"],
                        "shared_sample_count": row["shared_sample_count"],
                    }
                    for row in sorted(endpoints, key=lambda x: x["window_index"])
                ],
                "model_choice_and_independent_confirmation": "not_established",
            }
    if set(found) != set(expected) or distinct is None:
        raise ValueError("Native dataset or documented assay control missing")
    if any(_pin(root, Path(name)) != digest for name, digest in pins.items()) or any(
        hashlib.sha256((root / name).read_bytes()).hexdigest() != digest
        for name, digest in owner_pins.items()
    ):
        raise ValueError("Source changed while constructing dating graph")
    return {
        "schema_version": "swedish-dating-control-lineage.v1",
        "source_sha256": pins,
        "owner_sha256": owner_pins,
        "dataset_pairs": [found[key] for key in sorted(found)],
        "distinct_documented_assays": distinct,
        "source_native_assay_ids": len(global_assays),
        "source_native_ids_seen_across_datasets": sum(
            len(owners) > 1 for owners in global_assays.values()
        ),
        "cross_dataset_independence": "not_established; missing IDs, split samples and shared calibration remain possible",
        "paired_cereal_extrema": {
            "status": "refused",
            "reason": "No qualified matched cereal endpoint roster, reporting/denominator decisions or jointly admissible chronology/dependence set; see #2117, #2118 and #2119",
        },
        "scope": "Five existing same-core chronology pairs; source metadata and retained aggregate endpoints only, not a Swedish census or chronology accuracy assessment",
        "source_use": "internal review only; dating-record-specific redistribution permission not yet established",
    }


def main() -> None:
    """Write a deterministic source-bound dependence account."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, output = args.repository.resolve(), args.output.resolve()
    if not output.is_relative_to(root / "artifacts"):
        raise ValueError("Detailed dating evidence is limited to repository artifacts")
    result = review(root)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, ensure_ascii=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
