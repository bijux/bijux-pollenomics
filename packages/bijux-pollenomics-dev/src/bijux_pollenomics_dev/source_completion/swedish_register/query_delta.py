"""Compare two separately captured Neotoma Swedish pollen query responses."""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
from typing import Any

from .artifacts import new_artifact

QUERY_URL = "https://api.neotomadb.org/v2.0/data/datasets?gpid=5392&datasettype=pollen&limit=500"


def _identifier(value: Any) -> int:
    if type(value) is not int or value <= 0:
        raise ValueError("Native query identity must be a positive integer")
    return value


def _roster(
    document: dict[str, Any],
) -> tuple[set[int], dict[int, int], dict[int, tuple[int, int]]]:
    if document.get("status") != "success" or not isinstance(
        document.get("data"), list
    ):
        raise ValueError("Query response is not a successful data array")
    if len(document["data"]) >= 500:
        raise ValueError("Query response may be truncated by its declared limit")
    sites: set[int] = set()
    units: dict[int, int] = {}
    datasets: dict[int, tuple[int, int]] = {}
    for entry in document["data"]:
        site = entry["site"]
        site_id, unit_id = (
            _identifier(site["siteid"]),
            _identifier(site["collectionunitid"]),
        )
        if unit_id in units:
            raise ValueError("Query collection-unit identity is duplicated")
        sites.add(site_id)
        units[unit_id] = site_id
        if not isinstance(site["datasets"], list):
            raise ValueError("Query datasets must be a list")
        for dataset in site["datasets"]:
            dataset_id = _identifier(dataset["datasetid"])
            if dataset_id in datasets:
                raise ValueError("Query dataset identity is duplicated")
            datasets[dataset_id] = (site_id, unit_id)
    return sites, units, datasets


def _site_digest(sites: set[int]) -> str:
    return hashlib.sha256(
        ("\n".join(map(str, sorted(sites))) + "\n").encode()
    ).hexdigest()


def compare(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Compare returned native identities, not unobserved populations."""
    left_sites, left_units, left_datasets = _roster(before)
    right_sites, right_units, right_datasets = _roster(after)

    def partition(left: set[int], right: set[int]) -> dict[str, Any]:
        return {
            "before_count": len(left),
            "after_count": len(right),
            "shared_count": len(left & right),
            "added": sorted(right - left),
            "withdrawn": sorted(left - right),
        }

    return {
        "schema_version": "swedish-neotoma-query-delta.v1",
        "query_url": QUERY_URL,
        "before_response_records": len(before["data"]),
        "after_response_records": len(after["data"]),
        "sites": {
            **partition(left_sites, right_sites),
            "before_membership_sha256": _site_digest(left_sites),
            "after_membership_sha256": _site_digest(right_sites),
        },
        "collection_units": {
            **partition(set(left_units), set(right_units)),
            "owner_changes": [
                {
                    "id": key,
                    "before_site_id": left_units[key],
                    "after_site_id": right_units[key],
                }
                for key in sorted(left_units.keys() & right_units.keys())
                if left_units[key] != right_units[key]
            ],
        },
        "datasets": {
            **partition(set(left_datasets), set(right_datasets)),
            "owner_changes": [
                {
                    "id": key,
                    "before_site_unit": list(left_datasets[key]),
                    "after_site_unit": list(right_datasets[key]),
                }
                for key in sorted(left_datasets.keys() & right_datasets.keys())
                if left_datasets[key] != right_datasets[key]
            ],
        },
        "not_assessed": [
            "sample_membership",
            "chronology",
            "taxonomy",
            "physical_identity",
            "country_truth",
            "source_rights",
            "scientific_admission",
            "dependent_results",
        ],
        "scope": "Two bounded query responses with caller-declared endpoint and capture times; hashes do not authenticate their origin. Returned membership does not establish a national census or reasons for changes.",
    }


def write_delta(
    repository: Path,
    before: Path,
    before_sha256: str,
    before_captured_at: str,
    after: Path,
    after_sha256: str,
    after_captured_at: str,
    output: Path,
) -> None:
    """Bind both input bytes and their separately declared capture times."""
    captures = []
    for path, expected, captured_at in (
        (before, before_sha256, before_captured_at),
        (after, after_sha256, after_captured_at),
    ):
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("Query capture differs from its expected identity")
        timestamp = datetime.fromisoformat(captured_at)
        if timestamp.utcoffset() is None:
            raise ValueError("Query capture time requires an explicit timezone")
        captures.append((json.loads(raw), expected, captured_at, timestamp))
    if captures[0][3] > captures[1][3]:
        raise ValueError("Query capture times are out of order")
    result = compare(captures[0][0], captures[1][0])
    result["before_source_sha256"], result["before_captured_at"] = captures[0][1:3]
    result["after_source_sha256"], result["after_captured_at"] = captures[1][1:3]
    with new_artifact(repository, output, ".json") as handle:
        handle.write((json.dumps(result, sort_keys=True, indent=2) + "\n").encode())


def main() -> None:
    """Compare two captured source queries."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--before-sha256", required=True)
    parser.add_argument("--before-captured-at", required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--after-sha256", required=True)
    parser.add_argument("--after-captured-at", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_delta(
        args.repository,
        args.before,
        args.before_sha256,
        args.before_captured_at,
        args.after,
        args.after_sha256,
        args.after_captured_at,
        args.output,
    )


if __name__ == "__main__":
    main()
