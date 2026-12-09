"""Verify private intake custody without promoting historical source decisions."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any

from jsonschema import Draft202012Validator

INTAKE_SCHEMA = Path("data/source_intake_contract.schema.json")
INTAKE_IDS = {
    "EXT-2026-09-04-OPENLAND-001",
    "EXT-2026-09-04-OPENLAND-002",
    "EXT-2026-09-04-ROOTSI-001",
}
COUNTRIES = {"SE", "DK", "NO", "FI"}
CURRENT_REPORTS = {
    "EXT-2026-09-04-OPENLAND-002": (
        "docs/report/source-relations/openland-intake/report.json"
    ),
    "EXT-2026-09-04-ROOTSI-001": (
        "docs/report/source-relations/rootsi-landclim-overlap/report.json"
    ),
}


def _verified_evidence(
    root: Path,
    root_identity: tuple[int, int],
    relative: str,
    expected: dict[str, Any],
    *,
    capture: bool = False,
) -> bytes | None:
    """Verify an anchored regular file; optionally return the exact hashed bytes."""
    path = Path(relative)
    if path.is_absolute() or not path.parts or ".." in path.parts:
        raise ValueError("Missing or escaping intake evidence")
    try:
        directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError as error:
        raise ValueError("Missing or escaping intake evidence") from error
    try:
        root_stat = os.fstat(directory)
        if (root_stat.st_dev, root_stat.st_ino) != root_identity:
            raise ValueError("Missing or escaping intake evidence")
        try:
            for part in path.parts[:-1]:
                child = os.open(
                    part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory
                )
                os.close(directory)
                directory = child
            descriptor = os.open(
                path.parts[-1],
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                dir_fd=directory,
            )
        except OSError as error:
            raise ValueError("Missing or escaping intake evidence") from error
        with os.fdopen(descriptor, "rb") as stream:
            metadata = os.fstat(stream.fileno())
            if (
                not stat.S_ISREG(metadata.st_mode)
                or metadata.st_size != expected["bytes"]
            ):
                raise ValueError("Intake evidence identity changed")
            digest = hashlib.sha256()
            chunks = []
            size = 0
            while chunk := stream.read(1024 * 1024):
                size += len(chunk)
                if size > expected["bytes"]:
                    raise ValueError("Intake evidence identity changed")
                digest.update(chunk)
                if capture:
                    chunks.append(chunk)
            if size != expected["bytes"] or digest.hexdigest() != expected["sha256"]:
                raise ValueError("Intake evidence identity changed")
            return b"".join(chunks) if capture else None
    finally:
        os.close(directory)


def _json_object(content: bytes, label: str) -> dict[str, Any]:
    payload = json.loads(content)
    if not isinstance(payload, dict):
        raise ValueError(f"Expected JSON object: {label}")
    return payload


def build_intake_custody_report(
    repository: Path, private_source_root: Path
) -> dict[str, Any]:
    """Reconcile historical receipts with private bytes and current source reports."""
    repository = repository.resolve()
    schema_bytes = (repository / INTAKE_SCHEMA).read_bytes()
    schema = _json_object(schema_bytes, INTAKE_SCHEMA.as_posix())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    root = private_source_root.resolve()
    root_stat = root.stat()
    root_identity = (root_stat.st_dev, root_stat.st_ino)
    custody_path = root / "source-intakes/custody.json"
    custody_bytes = custody_path.read_bytes()
    custody = _json_object(custody_bytes, str(custody_path))
    if custody.get("schema_version") != "source-intake-custody.v1":
        raise ValueError("Unexpected intake custody schema")
    receipt_specs = custody.get("receipts")
    archive_specs = custody.get("archives")
    if not isinstance(receipt_specs, list) or not isinstance(archive_specs, list):
        raise ValueError("Incomplete intake custody inventory")
    if {row["intake_id"] for row in receipt_specs} != INTAKE_IDS:
        raise ValueError("Intake receipt identities are incomplete or changed")
    if len(receipt_specs) != len(INTAKE_IDS):
        raise ValueError("Duplicate intake receipt identity")
    expected_archive_ids = INTAKE_IDS - {"EXT-2026-09-04-OPENLAND-001"}
    if {row["intake_id"] for row in archive_specs} != expected_archive_ids or len(
        archive_specs
    ) != len(expected_archive_ids):
        raise ValueError("Materialized intake archive identities changed")

    archives = {row["intake_id"]: row for row in archive_specs}
    rows = []
    for record in sorted(receipt_specs, key=lambda row: row["intake_id"]):
        ident = record["intake_id"]
        receipt_bytes = _verified_evidence(
            root,
            root_identity,
            f"source-intakes/receipts/{record['path']}",
            record,
            capture=True,
        )
        assert receipt_bytes is not None
        receipt = _json_object(receipt_bytes, ident)
        if receipt.get("intake_id") != ident:
            raise ValueError(f"Receipt identity changed: {ident}")
        first_error = next(validator.iter_errors(receipt), None)
        if first_error is not None:
            location = "/".join(map(str, first_error.absolute_path)) or "root"
            raise ValueError(
                f"Invalid intake receipt contract: {ident}: {location} "
                f"({first_error.validator})"
            )
        coverage = receipt.get("country_coverage")
        if (
            not isinstance(coverage, list)
            or {row["country_code"] for row in coverage} != COUNTRIES
            or len(coverage) != len(COUNTRIES)
        ):
            raise ValueError(f"Four-country receipt coverage changed: {ident}")
        delivery = receipt["delivery"]
        if receipt["decision"]["public_release_allowed"] is not False:
            raise ValueError(f"Historical public release decision changed: {ident}")
        archive = archives.get(ident)
        observed_archive: dict[str, Any] | None = None
        if archive is None:
            if (
                delivery.get("materialization_status") != "unavailable"
                or delivery.get("sha256") is not None
                or delivery.get("byte_size") is not None
            ):
                raise ValueError(f"Unmaterialized receipt has archive claims: {ident}")
        else:
            if (
                delivery.get("materialization_status") != "received"
                or delivery.get("sha256") != archive["sha256"]
                or delivery.get("byte_size") != archive["bytes"]
            ):
                raise ValueError(f"Archive and receipt disagree: {ident}")
            _verified_evidence(root, root_identity, archive["relative_path"], archive)
            observed_archive = {
                "relative_private_path": archive["relative_path"],
                "bytes": archive["bytes"],
                "sha256": archive["sha256"],
                "verification": "byte_and_sha256_match",
            }
        rows.append(
            {
                "intake_id": ident,
                "receipt_sha256": record["sha256"],
                "historical_lifecycle_state": receipt["lifecycle_state"],
                "historical_delivery_state": delivery["materialization_status"],
                "historical_disposition": receipt["decision"]["disposition"],
                "historical_rights_status": receipt["rights"]["status"],
                "historical_public_release_allowed": receipt["decision"][
                    "public_release_allowed"
                ],
                "historical_country_coverage": sorted(
                    coverage, key=lambda row: row["country_code"]
                ),
                "verified_original_archive": observed_archive,
                "current_source_report": CURRENT_REPORTS.get(ident),
                "scientific_admission_from_custody": False,
            }
        )

    current_inputs = []
    for ident, relative in sorted(CURRENT_REPORTS.items()):
        path = repository / relative
        content = path.read_bytes()
        report = _json_object(content, relative)
        if ident.endswith("OPENLAND-002"):
            if report["source_archive"]["sha256"] != archives[ident]["sha256"]:
                raise ValueError("Current OpenLand report uses a different archive")
            if (
                report["independent_vegetation_benchmarks"] != 0
                or report["rights"]["public_map_or_export_authorized"] is not False
            ):
                raise ValueError("OpenLand independent benchmark posture changed")
        else:
            workbook_manifest = root / "landclim/rootsi-workbooks/manifest.json"
            workbooks = _json_object(
                workbook_manifest.read_bytes(), str(workbook_manifest)
            )
            if workbooks["archive_sha256"] != archives[ident]["sha256"]:
                raise ValueError("Retained Rootsi workbooks use a different archive")
            if any(report["admission"].values()):
                raise ValueError("Rootsi admission posture changed")
        current_inputs.append(
            {
                "intake_id": ident,
                "path": relative,
                "sha256": hashlib.sha256(content).hexdigest(),
            }
        )
    return {
        "schema_version": "source-intake-custody-review.v1",
        "intake_contract_sha256": hashlib.sha256(schema_bytes).hexdigest(),
        "private_custody_manifest_sha256": hashlib.sha256(custody_bytes).hexdigest(),
        "receipt_count": len(rows),
        "verified_original_archives": len(archive_specs),
        "country_claim_rows": len(rows) * len(COUNTRIES),
        "historical_receipts": rows,
        "current_source_report_inputs": current_inputs,
        "scientific_admission": "not_established_by_custody",
        "scope": "Historical receipt and original archive verification; current source reports retain scientific authority.",
    }


def main() -> int:
    """Run the CLI to verify private intake custody without promoting historical source decisions."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--private-source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = build_intake_custody_report(args.repository, args.private_source_root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(
        f"Verified {result['receipt_count']} receipts and {result['verified_original_archives']} archives"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
