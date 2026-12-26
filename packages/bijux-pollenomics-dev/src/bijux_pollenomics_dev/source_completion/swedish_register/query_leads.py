"""Qualify newly returned query identities without admitting reconstructions."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.client import positive_native_id

from .artifacts import new_artifact
from .query_delta import compare


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def assess(
    before: bytes,
    after: bytes,
    delta: dict[str, Any],
    manifest: dict[str, Any],
    source_root: Path,
) -> dict[str, Any]:
    """Bind additions to captured provider metadata without interpreting models."""
    if delta.get("schema_version") != "swedish-neotoma-query-delta.v1":
        raise ValueError("Query delta schema differs")
    if (
        _sha(before) != delta["before_source_sha256"]
        or _sha(after) != delta["after_source_sha256"]
    ):
        raise ValueError("Query bodies differ from the delta receipt")
    newer = json.loads(after)
    expected = compare(json.loads(before), newer)
    for key in ("sites", "collection_units", "datasets", "query_url"):
        if expected[key] != delta[key]:
            raise ValueError("Query delta does not reproduce from its captured bodies")
    if manifest.get("schema_version") != "neotoma-query-lead-capture.v1":
        raise ValueError("Provider lead capture schema differs")
    root = source_root.resolve(strict=True)
    sources: dict[tuple[str, int], tuple[dict[str, Any], dict[str, Any]]] = {}
    for entry in manifest["sources"]:
        kind, native_id = entry["kind"], entry["native_id"]
        if (
            kind not in {"site", "dataset"}
            or type(native_id) is not int
            or native_id <= 0
        ):
            raise ValueError("Invalid provider metadata identity")
        source_key = (kind, native_id)
        endpoint = "sites" if kind == "site" else "datasets"
        if (
            source_key in sources
            or entry["http_status"] != 200
            or not entry["captured_utc"]
        ):
            raise ValueError(
                "Provider metadata is duplicated or not successfully captured"
            )
        if (
            entry["url"]
            != f"https://api.neotomadb.org/v2.0/data/{endpoint}/{native_id}"
        ):
            raise ValueError("Provider endpoint differs from its native identity")
        relative = Path(entry["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Provider metadata path must be relative")
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root):
            raise ValueError("Provider metadata escaped its evidence root")
        raw = path.read_bytes()
        if _sha(raw) != entry["sha256"]:
            raise ValueError("Provider metadata differs from its capture identity")
        body = json.loads(raw)
        if (
            body.get("status") != "success"
            or not isinstance(body.get("data"), list)
            or len(body["data"]) != 1
        ):
            raise ValueError("Provider metadata response is missing or ambiguous")
        sources[source_key] = (entry, body["data"][0])
    added_sites = set(expected["sites"]["added"])
    query_rows = [
        entry["site"]
        for entry in newer["data"]
        if entry["site"]["siteid"] in added_sites
    ]
    query_datasets = {
        dataset["datasetid"] for row in query_rows for dataset in row["datasets"]
    }
    query_units = {row["collectionunitid"] for row in query_rows}
    if (
        any(not row["datasets"] for row in query_rows)
        or set(expected["collection_units"]["added"]) - query_units
        or set(expected["datasets"]["added"]) - query_datasets
        or any(
            expected[k]["withdrawn"] for k in ("sites", "collection_units", "datasets")
        )
        or expected["collection_units"]["owner_changes"]
        or expected["datasets"]["owner_changes"]
    ):
        raise ValueError("Other query changes require a separate source review")
    if {i for kind, i in sources if kind == "site"} != added_sites or {
        i for kind, i in sources if kind == "dataset"
    } != query_datasets:
        raise ValueError(
            "Provider metadata captures do not cover exactly the new query leads"
        )
    leads = []
    for query_site in query_rows:
        site_id, unit_id = query_site["siteid"], query_site["collectionunitid"]
        site_entry, provider_site = sources[("site", site_id)]
        if positive_native_id(provider_site["siteid"]) != site_id:
            raise ValueError("Provider site identity differs from the query")
        provider_links = {
            (
                positive_native_id(unit["collectionunitid"]),
                positive_native_id(dataset["datasetid"]),
                dataset["datasettype"],
            )
            for unit in provider_site["collectionunits"]
            for dataset in unit["datasets"]
        }
        context = sorted(
            {
                dataset_id
                for owner, dataset_id, kind in provider_links
                if owner == unit_id and kind == "geochronologic"
            }
        )
        site_unit_types = sorted(
            {
                unit.get("collectionunittype")
                for unit in provider_site["collectionunits"]
                if positive_native_id(unit["collectionunitid"]) == unit_id
                and unit.get("collectionunittype") is not None
            }
        )
        for query_dataset in query_site["datasets"]:
            dataset_id = query_dataset["datasetid"]
            if (
                unit_id,
                dataset_id,
                query_dataset["datasettype"],
            ) not in provider_links:
                raise ValueError(
                    "Provider site does not report the query dataset owner"
                )
            dataset_entry, wrapper = sources[("dataset", dataset_id)]
            dataset_site = wrapper["site"]
            matching = [
                row
                for row in dataset_site["datasets"]
                if positive_native_id(row["datasetid"]) == dataset_id
            ]
            if (
                positive_native_id(dataset_site["siteid"]) != site_id
                or positive_native_id(dataset_site["collectionunitid"]) != unit_id
                or len(matching) != 1
                or matching[0]["datasettype"] != query_dataset["datasettype"]
            ):
                raise ValueError("Provider dataset owner differs from the query")
            query_unit_type = query_site.get("unittype")
            dataset_unit_type = dataset_site.get("unittype")
            unit_labels = [query_unit_type, dataset_unit_type, *site_unit_types]
            unit_status = (
                "unresolved"
                if query_unit_type is None
                or dataset_unit_type is None
                or not site_unit_types
                else "matching"
                if len(set(unit_labels)) == 1
                else "conflict"
            )
            leads.append(
                {
                    "source_partition": "neotoma",
                    "query_membership": "added_in_after_query",
                    "site_id": site_id,
                    "collection_unit_id": unit_id,
                    "dataset_id": dataset_id,
                    "query_site_name": query_site.get("sitename"),
                    "provider_site_name": provider_site.get("sitename"),
                    "provider_unit_type": dataset_site.get("unittype"),
                    "query_unit_type": query_unit_type,
                    "site_endpoint_unit_types": site_unit_types,
                    "unit_type_consistency": unit_status,
                    "provider_dataset_type": matching[0]["datasettype"],
                    "provider_doi": matching[0].get("doi"),
                    "provider_reported_age_ranges": matching[0].get("agerange"),
                    "linked_geochronologic_dataset_ids": context,
                    "provider_site_sha256": site_entry["sha256"],
                    "provider_site_captured_utc": site_entry["captured_utc"],
                    "provider_dataset_sha256": dataset_entry["sha256"],
                    "provider_dataset_captured_utc": dataset_entry["captured_utc"],
                    "source_rights": "unassessed",
                    "country_assignment": "unassessed",
                    "physical_receptor": "unassessed",
                    "chronology_selection": "unassessed",
                    "lra_admission": "unassessed",
                }
            )
    return {
        "schema_version": "swedish-query-leads.v1",
        "before_query_sha256": _sha(before),
        "after_query_sha256": _sha(after),
        "after_query_captured_at": delta["after_captured_at"],
        "leads": sorted(
            leads,
            key=lambda row: (
                row["site_id"],
                row["collection_unit_id"],
                row["dataset_id"],
            ),
        ),
        "scope": "Provider metadata identity only; reported age ranges are not selected chronologies. Capture hashes do not authenticate origin, physical identity, geography, rights or model readiness.",
    }


def write_leads(
    repository: Path,
    before: Path,
    after: Path,
    delta: Path,
    delta_sha256: str,
    manifest: Path,
    manifest_sha256: str,
    output: Path,
) -> None:
    """Check capture manifests and publish a confined, non-overwriting receipt."""
    delta_raw, manifest_raw = delta.read_bytes(), manifest.read_bytes()
    if _sha(delta_raw) != delta_sha256 or _sha(manifest_raw) != manifest_sha256:
        raise ValueError(
            "Lead manifest or query delta differs from its expected identity"
        )
    result = assess(
        before.read_bytes(),
        after.read_bytes(),
        json.loads(delta_raw),
        json.loads(manifest_raw),
        manifest.parent,
    )
    result["query_delta_sha256"] = delta_sha256
    result["provider_manifest_sha256"] = manifest_sha256
    with new_artifact(repository, output, ".json") as handle:
        handle.write(
            (
                json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
            ).encode()
        )


def main() -> None:
    """Write the source-qualified query lead account."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--delta", type=Path, required=True)
    parser.add_argument("--delta-sha256", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_leads(
        args.repository,
        args.before,
        args.after,
        args.delta,
        args.delta_sha256,
        args.manifest,
        args.manifest_sha256,
        args.output,
    )


if __name__ == "__main__":
    main()
