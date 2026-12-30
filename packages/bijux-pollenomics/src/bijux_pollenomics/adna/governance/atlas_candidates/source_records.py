"""Load domain-owned source-native animal evidence and review metadata."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from ....core.records import require_record_rows
from ...domain.source_text import required_source_text, source_text_or_empty
from .point_inputs import read_point_file

_PROJECT_SCOPE_RULES = {
    ("domesticated_core_curated", "domesticated_core", False): "domesticated_core",
    ("archive_pending_paper_linkage", "domesticated_core", False): (
        "domesticated_core"
    ),
    ("wild_or_progenitor_context", "wild_or_progenitor_context", False): (
        "wild_or_progenitor_context"
    ),
    ("comparator_only", "domesticated_core", True): "comparator",
    ("comparator_only", "ancient_comparator", True): "comparator",
}


def _load_locality_rows(species_root: Path) -> list[dict[str, object]]:
    path = species_root / "normalized" / "locality_summaries.json"
    raw = read_point_file(species_root, path.relative_to(species_root).as_posix())
    if raw is None:
        return []
    payload = json.loads(raw.decode("utf-8"))
    rows = payload.get("localities", [])
    return [row for row in rows if isinstance(row, dict)]


def _load_sample_rows(species_root: Path) -> list[dict[str, object]]:
    path = species_root / "normalized" / "sample_records.json"
    raw = read_point_file(species_root, path.relative_to(species_root).as_posix())
    if raw is None:
        return []
    payload = json.loads(raw.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Animal atlas sample inventory must be an object")
    rows = list(require_record_rows(payload, "samples"))
    seen: set[str] = set()
    for row in rows:
        identity = row.get("identity")
        token = identity.get("stable_token") if isinstance(identity, dict) else None
        if not isinstance(token, str) or not token.strip() or token != token.strip():
            raise ValueError(
                "Animal atlas sample inventory has an invalid canonical identity"
            )
        if token in seen:
            raise ValueError(f"Duplicate animal atlas sample identity: {token}")
        seen.add(token)
    return rows


def _load_coordinate_provenance_lookup(
    species_root: Path,
) -> dict[tuple[str, str], dict[str, object]]:
    path = species_root / "normalized" / "coordinate_provenance.json"
    raw = read_point_file(species_root, path.relative_to(species_root).as_posix())
    if raw is None:
        return {}
    payload = json.loads(raw.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Animal locality provenance must be an object")
    return _index_locality_provenance(
        require_record_rows(payload, "coordinate_provenance")
    )


def _load_site_evidence_lookup(
    species_root: Path,
) -> dict[tuple[str, str], dict[str, object]]:
    path = species_root / "normalized" / "site_evidence.json"
    raw = read_point_file(species_root, path.relative_to(species_root).as_posix())
    if raw is None:
        return {}
    payload = json.loads(raw.decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Animal locality provenance must be an object")
    return _index_locality_provenance(require_record_rows(payload, "site_evidence"))


def _index_locality_provenance(
    rows: tuple[dict[str, object], ...],
) -> dict[tuple[str, str], dict[str, object]]:
    lookup: dict[tuple[str, str], dict[str, object]] = {}
    for row in rows:
        accession = required_source_text(
            row.get("project_accession"), "project_accession"
        )
        site = required_source_text(row.get("site_label"), "site_label")
        key = (accession, site)
        if key in lookup and lookup[key] != row:
            raise ValueError(f"Conflicting animal locality provenance: {key!r}")
        lookup[key] = row
    return lookup


def _lookup_project_locality_row(
    lookup: dict[tuple[str, str], dict[str, object]],
    *,
    project_accession: str,
    locality_text: str,
) -> dict[str, object] | None:
    return lookup.get((project_accession, locality_text))


def _load_citation_lookup(species_root: Path) -> dict[str, dict[str, str]]:
    path = species_root / "manifests" / "citation_manifest.csv"
    raw = read_point_file(species_root, path.relative_to(species_root).as_posix())
    if raw is None:
        return {}
    lookup: dict[str, dict[str, str]] = {}
    with io.StringIO(raw.decode("utf-8"), newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            accession = required_source_text(
                row.get("project_accession"), "project_accession"
            )
            lookup[accession] = {
                "paper_title": source_text_or_empty(row.get("paper_title")).strip(),
                "paper_doi": source_text_or_empty(row.get("paper_doi")).strip(),
                "publication_year": source_text_or_empty(
                    row.get("publication_year")
                ).strip(),
                "journal_title": source_text_or_empty(row.get("journal_title")).strip(),
            }
    return lookup


def _load_review_lookup(species_root: Path) -> dict[str, dict[str, str]]:
    path = species_root / "review" / "species_review.json"
    raw = read_point_file(species_root, path.relative_to(species_root).as_posix())
    if raw is None:
        return {}
    payload = json.loads(raw.decode("utf-8"))
    lookup: dict[str, dict[str, str]] = {}
    for key in (
        "accepted_projects",
        "rejected_projects",
        "too_weak_projects",
        "comparator_projects",
        "nordic_unmapped_leads",
    ):
        rows = payload.get(key, [])
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            accession = required_source_text(
                row.get("project_accession"), "project_accession"
            )
            qualified = {
                "support_class": source_text_or_empty(row.get("support_class", "")),
                "reason": source_text_or_empty(row.get("reason", "")),
                "paper_title": source_text_or_empty(row.get("paper_title", "")),
                "paper_doi": source_text_or_empty(row.get("paper_doi", "")),
            }
            if key == "nordic_unmapped_leads":
                # This secondary view cannot replace a recorded review decision.
                lookup.setdefault(accession, qualified)
            elif accession in lookup and lookup[accession] != qualified:
                raise ValueError(
                    f"Conflicting primary animal project review: {accession}"
                )
            else:
                lookup[accession] = qualified
    return lookup


def _load_project_animal_scope_lookup(species_root: Path) -> dict[str, str] | None:
    path = species_root / "normalized" / "project_summaries.json"
    raw = read_point_file(species_root, path.relative_to(species_root).as_posix())
    if raw is None:
        return None
    payload = json.loads(raw.decode("utf-8"))
    if not isinstance(payload, dict):
        return {}
    rows = payload.get("projects", [])
    if not isinstance(rows, list):
        return {}
    lookup: dict[str, str] = {}
    seen_accessions: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        accession = required_source_text(
            row.get("project_accession"), "project_accession"
        )
        if accession in seen_accessions:
            lookup.pop(accession, None)
            continue
        seen_accessions.add(accession)
        comparator_status = row.get("comparator_status")
        if not isinstance(comparator_status, bool):
            continue
        rule = (
            source_text_or_empty(row.get("support_class")).strip(),
            source_text_or_empty(row.get("domestication_scope")).strip(),
            comparator_status,
        )
        scope = _PROJECT_SCOPE_RULES.get(rule)
        if scope is not None:
            lookup[accession] = scope
    return lookup


def _animal_scope_for(species_root: Path) -> str:
    """Retain the legacy species-level review helper outside sample admission."""
    payload = json.loads(
        (species_root / "reports" / "support_summary.json").read_text(encoding="utf-8")
    )
    dataset_review = payload.get("dataset_review", {})
    return (
        "comparator"
        if isinstance(dataset_review, dict)
        and source_text_or_empty(dataset_review.get("product_role")).strip()
        == "comparator"
        else "domesticated_core"
    )
