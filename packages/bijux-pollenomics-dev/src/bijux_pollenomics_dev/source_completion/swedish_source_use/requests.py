"""Prepare unsent source-qualified requests for restricted Swedish leads."""

from __future__ import annotations

from collections.abc import Mapping
import hashlib
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

_HANDLES = ("ADRAN", "GARASEL", "LEVEANIE")


def _capture(path: Path, expected: str) -> bytes:
    if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
        raise ValueError("Source digest is invalid")
    raw = read_regular_file(path, max_bytes=32 * 1024 * 1024)
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Source metadata differs from the declared identity")
    return raw


def prepare_requests(
    report_path: Path,
    report_sha256: str,
    manifest_path: Path,
    manifest_sha256: str,
    metadata_paths: Mapping[str, Path],
) -> dict[str, Any]:
    """Return unsent drafts; source-reported creators are not verified custodians."""
    if set(metadata_paths) != set(_HANDLES):
        raise ValueError("All three named metadata leads are required")
    report_raw = _capture(report_path, report_sha256)
    manifest_raw = _capture(manifest_path, manifest_sha256)
    report = json.loads(report_raw)
    manifest = json.loads(manifest_raw)
    leads = report["epd_metadata_screen"]["named_leads"]
    sources = manifest["sources"]
    requests = []
    captured: list[tuple[Path, bytes]] = []
    for handle in _HANDLES:
        selected = [row for row in leads if row.get("core_handle") == handle]
        if len(selected) != 1:
            raise ValueError("Named lead is missing or duplicated")
        lead = selected[0]
        expected_name = f"pangaea-{handle.lower()}-pollen-metadata.jsonld"
        matching = [
            row for row in sources if row.get("file", "").endswith("/" + expected_name)
        ]
        if len(matching) != 1 or metadata_paths[handle].name != expected_name:
            raise ValueError("Metadata source is missing or ambiguous")
        source = matching[0]
        raw = _capture(metadata_paths[handle], source["sha256"])
        captured.append((metadata_paths[handle], raw))
        metadata = json.loads(raw)
        creator = metadata.get("creator")
        name = creator.get("name") if isinstance(creator, dict) else None
        doi = lead.get("pangaea_pollen_doi")
        if (
            not isinstance(name, str)
            or not name.strip()
            or not isinstance(doi, str)
            or metadata.get("identifier") != "https://doi.org/" + doi
            or metadata.get("conditionsOfAccess") != "access rights needed"
        ):
            raise ValueError("Metadata identity, creator or access condition differs")
        requests.append(
            {
                "core_handle": handle,
                "pollen_doi": doi,
                "age_metadata_dois": lead["age_determination_metadata_dois"],
                "candidate_contact_name": name,
                "contact_authority": "Source-reported creator; current custodian and contact details are unverified.",
                "route": "Confirm the responsible custodian through the dataset access route before contacting anyone.",
                "status": "draft_not_sent",
                "rights": "unassessed",
                "prior_processing": (
                    "recorded_numeric_processing"
                    if lead.get("prior_source_processing")
                    else "possible_same_name_processing_physical_identity_unresolved"
                    if lead.get("possible_prior_source_processing")
                    else "not_established_by_this_metadata"
                ),
                "request": [
                    "Confirm physical core identity, native sample and analysis identifiers, depths and source version.",
                    "Provide available pollen counts, taxon labels, measurement units, chronology observations and selected age model with provenance.",
                    "State permissions and conditions separately for analysis, internal and derivative use, public release, coordinates, maps and downloadable exports, including attribution and redistribution.",
                ],
                "metadata_sha256": source["sha256"],
            }
        )
    for path, raw in [
        (report_path, report_raw),
        (manifest_path, manifest_raw),
        *captured,
    ]:
        if read_regular_file(path, max_bytes=32 * 1024 * 1024) != raw:
            raise ValueError("Source metadata changed while preparing requests")
    return {
        "status": "drafts_not_sent",
        "scope": "Metadata leads only; no identity, permission or scientific admission established.",
        "source_report_sha256": report_sha256,
        "metadata_manifest_sha256": manifest_sha256,
        "requests": requests,
    }
