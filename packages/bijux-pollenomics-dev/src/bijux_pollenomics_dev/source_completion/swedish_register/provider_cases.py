"""Compare dated provider case captures with a frozen Swedish register."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from typing import Any

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

from bijux_pollenomics.collection.sources.neotoma.client import positive_native_id

from .artifacts import new_artifact
from .coverage import coverage


def assess(
    table: pa.Table, manifest: dict[str, Any], source_root: Path
) -> dict[str, Any]:
    """Compare native keys; a returned or empty API result is not a geography decision."""
    coverage(table)
    if manifest.get("schema_version") != "neotoma-provider-case-capture.v1":
        raise ValueError("Provider case capture schema differs")
    root = source_root.resolve(strict=True)
    sources: dict[tuple[str, int], tuple[dict[str, Any], dict[str, Any]]] = {}
    for entry in manifest["sources"]:
        kind, native_id = entry["kind"], entry["native_id"]
        if (
            kind not in {"site", "datasets", "frozen"}
            or type(native_id) is not int
            or native_id <= 0
        ):
            raise ValueError("Invalid provider source identity")
        key = (kind, native_id)
        if key in sources or entry["http_status"] != 200 or not entry["captured_utc"]:
            raise ValueError(
                "Provider source is duplicated or not successfully captured"
            )
        expected_url = f"https://api.neotomadb.org/v2.0/data/{'sites' if kind == 'site' else kind}/{native_id}"
        if entry["url"] != expected_url:
            raise ValueError("Provider endpoint differs from its native identity")
        relative = Path(entry["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Provider source path is not relative")
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root):
            raise ValueError("Provider source escaped its evidence root")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError("Provider source differs from its captured identity")
        document = json.loads(raw)
        if (
            not isinstance(document, dict)
            or document.get("status") != "success"
            or not isinstance(document.get("data"), list)
        ):
            raise ValueError("Provider response is not a successful data array")
        sources[key] = (entry, document)
    rows = table.to_pylist()
    support = {
        kind: Counter(row["site_id"] for row in rows if row["entity_kind"] == kind)
        for kind in ("collection_unit", "dataset", "sample")
    }
    sites = {
        row["source_site_id"]: row
        for row in rows
        if row["entity_kind"] == "site"
        and (row["country_code"] == "SE") != row["query_member"]
    }
    supplied_sites = {native_id for kind, native_id in sources if kind == "site"}
    if supplied_sites != sites.keys():
        raise ValueError(
            "Provider site captures do not match register difference cases"
        )
    cases: dict[int, dict[str, Any]] = {}
    for native_id, site in sorted(sites.items()):
        entry, response = sources[("site", native_id)]
        data = response["data"]
        if len(data) > 1 or (
            data and positive_native_id(data[0].get("siteid")) != native_id
        ):
            raise ValueError("Provider site response is ambiguous or misidentified")
        cases[native_id] = {
            "site_id": native_id,
            "source_name": site["source_name"],
            "recorded_source_geopolitical": site["source_geopolitical"],
            "country_code": site["country_code"],
            "country_decision_method": site["country_decision_method"],
            "country_decision_status": site["country_decision_status"],
            "country_ambiguity_reason": site["country_ambiguity_reason"],
            "boundary_version": site["boundary_version"],
            "retained_collection_units": support["collection_unit"][site["site_id"]],
            "retained_datasets": support["dataset"][site["site_id"]],
            "retained_samples": support["sample"][site["site_id"]],
            "query_relation": "assigned_only"
            if site["country_code"] == "SE"
            else "query_only",
            "current_site_response": "one_matching_site"
            if data
            else "empty_data_array",
            "current_site_provider_name": data[0].get("sitename") if data else None,
            "current_site_captured_utc": entry["captured_utc"],
            "current_site_sha256": entry["sha256"],
            "frozen_datasets": [],
        }
    datasets = {
        row["dataset_id"]: row for row in rows if row["entity_kind"] == "dataset"
    }
    samples: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        if row["entity_kind"] == "sample":
            samples[row["dataset_id"]].add(row["sample_id"])
    for (kind, dataset_id), (entry, response) in sorted(sources.items()):
        if kind != "frozen":
            continue
        if len(response["data"]) != 1:
            raise ValueError("Frozen dataset response is missing or ambiguous")
        download = response["data"][0]["download"]["data"]
        frozen_site = download["site"]
        site_id = positive_native_id(frozen_site["siteid"])
        dataset_key = f"neotoma:dataset:{dataset_id}"
        if site_id not in cases or dataset_key not in datasets:
            raise ValueError("Frozen dataset is outside the selected cases")
        owner = datasets[dataset_key]
        if (
            positive_native_id(frozen_site["dataset"]["datasetid"]) != dataset_id
            or positive_native_id(frozen_site["collectionunit"]["collectionunitid"])
            != positive_native_id(
                owner["collection_unit_id"].rsplit(":", 1)[-1], allow_decimal_text=True
            )
            or owner["site_id"] != sites[site_id]["site_id"]
        ):
            raise ValueError("Frozen dataset owner differs from the register")
        native_samples = [sample["sampleid"] for sample in download["samples"]]
        if any(type(value) is not int or value <= 0 for value in native_samples) or len(
            set(native_samples)
        ) != len(native_samples):
            raise ValueError("Frozen sample identities are invalid or duplicated")
        frozen_ids = {f"neotoma:sample:{value}" for value in native_samples}
        retained_ids = samples[dataset_key]
        current = sources.get(("datasets", dataset_id))
        current_status = "not_captured"
        if current is not None:
            current_data = current[1]["data"]
            if len(current_data) > 1 or (
                current_data
                and positive_native_id(current_data[0].get("datasetid")) != dataset_id
            ):
                raise ValueError(
                    "Current dataset response is ambiguous or misidentified"
                )
            current_status = (
                "nonempty_data_array" if current_data else "empty_data_array"
            )
        cases[site_id]["frozen_datasets"].append(
            {
                "dataset_id": dataset_id,
                "collection_unit_id": frozen_site["collectionunit"]["collectionunitid"],
                "provider_site_name": frozen_site["sitename"],
                "provider_geopolitical": frozen_site.get("geopolitical"),
                "frozen_sample_count": len(frozen_ids),
                "retained_sample_count": len(retained_ids),
                "shared_sample_count": len(frozen_ids & retained_ids),
                "frozen_only_count": len(frozen_ids - retained_ids),
                "retained_only_count": len(retained_ids - frozen_ids),
                "frozen_captured_utc": entry["captured_utc"],
                "frozen_sha256": entry["sha256"],
                "current_dataset_response": current_status,
                "current_dataset_captured_utc": current[0]["captured_utc"]
                if current
                else None,
                "current_dataset_sha256": current[0]["sha256"] if current else None,
            }
        )
    if {native_id for kind, native_id in sources if kind == "datasets"} - {
        native_id for kind, native_id in sources if kind == "frozen"
    }:
        raise ValueError("A current dataset capture lacks its frozen comparison")
    provenance = json.loads(table.schema.metadata[b"bijux.source_register"])
    return {
        "schema_version": "swedish-provider-case-review.v1",
        "query_captured_at": provenance["query_captured_at"],
        "query_sha256": provenance["query_sha256"],
        "source_snapshot": provenance["source_snapshot"],
        "cases": list(cases.values()),
        "scope": "Endpoint observations are separately dated. Empty responses do not establish deletion, geography or the cause of an earlier query difference. Matching native identifiers do not prove physical identity or rights.",
    }


def write_review(
    repository: Path,
    register: Path,
    register_sha256: str,
    manifest: Path,
    manifest_sha256: str,
    output: Path,
) -> None:
    """Bind a private review to the exact register and provider capture bytes."""
    register_raw, manifest_raw = register.read_bytes(), manifest.read_bytes()
    if (
        hashlib.sha256(register_raw).hexdigest() != register_sha256
        or hashlib.sha256(manifest_raw).hexdigest() != manifest_sha256
    ):
        raise ValueError("Case-review inputs differ from their expected identities")
    result = assess(
        pq.read_table(pa.BufferReader(register_raw)),
        json.loads(manifest_raw),
        manifest.parent,
    )
    result["register_sha256"] = register_sha256
    result["capture_manifest_sha256"] = manifest_sha256
    with new_artifact(repository, output, ".json") as handle:
        handle.write(
            (
                json.dumps(result, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
            ).encode()
        )


def main() -> None:
    """Write the source-qualified provider case review."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--register", type=Path, required=True)
    parser.add_argument("--register-sha256", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_review(
        args.repository,
        args.register,
        args.register_sha256,
        args.manifest,
        args.manifest_sha256,
        args.output,
    )


if __name__ == "__main__":
    main()
