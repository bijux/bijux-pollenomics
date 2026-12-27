"""Materialize the retained Swedish source register from checked source bytes."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)

from .chronology_ownership import verify_age_claims
from .model import reconcile_register, register_records
from .occurrence_ownership.check import expected_occurrences, verify_register
from .parquet import write_register

RELATIONAL = Path("data/neotoma/relational")
RAW = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads")
SCREEN = Path("docs/report/source-relations/neotoma/pollen-screen/report.json")
QUERY_DECLARATION = Path(
    "docs/report/source-relations/neotoma/swedish-cohort-availability/sources.json"
)
QUERY_NAME = "neotoma-sweden-datasets-current.json"
AVAILABILITY = Path(
    "docs/report/source-relations/neotoma/swedish-cohort-availability/report.json"
)


def _read_object(path: Path) -> tuple[dict[str, Any], bytes]:
    raw = path.read_bytes()
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Source document must be a JSON object")
    return value, raw


def _digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _surface(
    repository: Path, manifest: dict[str, Any], name: str
) -> list[dict[str, Any]]:
    root = (repository / RELATIONAL).resolve(strict=True)
    surface = manifest["surfaces"][name]
    parts = surface["parts"]
    if len(parts) != surface["part_count"]:
        raise ValueError("Relational part inventory is incomplete")
    all_rows: list[dict[str, Any]] = []
    for index, part in enumerate(parts, 1):
        relative = Path(part["path"])
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or part["part_number"] != index
        ):
            raise ValueError("Invalid relational part identity")
        path = (root / relative).resolve(strict=True)
        if not path.is_relative_to(root):
            raise ValueError("Relational part escaped its source root")
        document, raw = _read_object(path)
        if (
            _digest(raw) != part["sha256"]
            or document["schema_version"] != part["schema_version"]
            or document["relational_snapshot_schema_version"]
            != manifest["relational_snapshot_schema_version"]
            or document["surface_schema_version"] != surface["schema_version"]
            or document["source_family"] != manifest["source_family"]
            or document["part_number"] != index
            or document["part_count"] != len(parts)
            or document["surface"] != name
            or document["build_id"] != manifest["build_id"]
            or document["source_snapshot_id"] != manifest["source_snapshot_id"]
            or document["row_count"] != part["row_count"]
            or len(document["rows"]) != part["row_count"]
        ):
            raise ValueError("Relational part disagrees with its source manifest")
        all_rows.extend(document["rows"])
    if len(all_rows) != surface["row_count"]:
        raise ValueError("Relational surface count differs from its source manifest")
    return all_rows


def capture(
    repository: Path,
    query: Path,
    output: Path,
    screen_sha256: str,
    availability_sha256: str,
) -> dict[str, int]:
    """Verify the declared inputs and write a private source-identity artifact."""
    root = repository.resolve(strict=True)
    declaration, _ = _read_object(root / QUERY_DECLARATION)
    matching = [row for row in declaration["sources"] if row["file"] == QUERY_NAME]
    if len(matching) != 1:
        raise ValueError("Swedish query declaration is missing or ambiguous")
    query_document, query_raw = _read_object(query)
    if (
        _digest(query_raw) != matching[0]["sha256"]
        or query_document["status"] != "success"
    ):
        raise ValueError("Captured Swedish query differs from its declared identity")
    manifest, manifest_raw = _read_object(root / RELATIONAL / "manifest.json")
    if (
        manifest.get("schema_version")
        != "neotoma-relational-materialization-manifest.v1"
        or manifest.get("source_family") != "neotoma"
    ):
        raise ValueError("Relational source schema or family differs")
    evidence = read_neotoma_evidence(root / RAW, root / RELATIONAL)
    if evidence.manifest()["source_snapshot_id"] != manifest["source_snapshot_id"]:
        raise ValueError("Native source and relational snapshot differ")
    manifest_sha = _digest(manifest_raw)
    screen, screen_raw = _read_object(root / SCREEN)
    if (
        manifest_sha != declaration["relational_manifest_sha256"]
        or _digest(screen_raw) != screen_sha256
        or screen["normalized_manifest_sha256"] != manifest_sha
        or screen["normalized_build_id"] != manifest["build_id"]
    ):
        raise ValueError("Query, relational source and screen identities differ")
    query_occurrences = [entry["site"]["siteid"] for entry in query_document["data"]]
    if any(type(value) is not int or value <= 0 for value in query_occurrences):
        raise ValueError("Invalid query site identifier")
    query_ids = set(query_occurrences)
    membership_sha = _digest(("\n".join(map(str, sorted(query_ids))) + "\n").encode())
    availability, availability_raw = _read_object(root / AVAILABILITY)
    inventory = availability["neotoma_inventory"]
    if (
        _digest(availability_raw) != availability_sha256
        or availability["source_capture_utc"] != declaration["source_capture_utc"]
        or availability["relational_manifest_sha256"] != manifest_sha
        or inventory["source_sha256"] != _digest(query_raw)
        or inventory["records"] != len(query_document["data"])
        or inventory["unique_site_ids"] != len(query_ids)
        or inventory["site_ids_sha256_newline_utf8"] != membership_sha
    ):
        raise ValueError(
            "Query membership disagrees with its retained availability review"
        )
    surfaces = {
        "site": _surface(root, manifest, "sites"),
        "collection_unit": _surface(root, manifest, "collection_units"),
        "dataset": _surface(root, manifest, "datasets"),
        "sample": _surface(root, manifest, "samples"),
    }
    expected = expected_occurrences(surfaces, query_ids)
    register = reconcile_register(
        surfaces["site"],
        surfaces["collection_unit"],
        surfaces["dataset"],
        surfaces["sample"],
        screen["sample_decisions"],
        query_ids,
        owner_statuses=dict(evidence.selected_owner_statuses),
    )
    verify_register(expected, register_records(register))
    verify_age_claims(register, _surface(root, manifest, "age_claims"))
    evidence.assert_unchanged()
    write_register(
        register,
        repository=root,
        output=output,
        source_snapshot=manifest["source_snapshot_id"],
        relational_manifest_sha256=manifest_sha,
        screen_sha256=screen_sha256,
        query_sha256=_digest(query_raw),
        query_captured_at=declaration["source_capture_utc"],
        query_membership_sha256=membership_sha,
        availability_sha256=availability_sha256,
        owner_evidence_status=evidence.owner_evidence_status,
        unresolved_inventory_occurrences=evidence.unresolved_inventory_occurrences,
    )
    return {
        "sites": len(register.sites),
        "collection_units": len(register.units),
        "datasets": len(register.datasets),
        "samples": len(register.samples),
    }


def main() -> None:
    """Capture a source-qualified Swedish register."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--query", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--screen-sha256", required=True)
    parser.add_argument("--availability-sha256", required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            capture(
                args.repository,
                args.query,
                args.output,
                args.screen_sha256,
                args.availability_sha256,
            ),
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
