from __future__ import annotations

from collections.abc import Mapping
import json
from pathlib import Path

from .....adna.domain.source_text import source_text_or_empty
from .....adna.governance.atlas_candidates.point_inputs import AnimalPointInputs
from .....adna.governance.atlas_candidates.sample_support import (
    _atlas_admitted_sample_rows,
    _sample_locality_token,
)
from .....adna.species.definitions import build_species_support_matrix
from .....adna.workflow.paths import adna_species_dir


def build_sample_rows(
    country: str,
    localities: list[dict[str, object]],
    sample_lookup: dict[str, dict[str, object]],
) -> list[dict[str, object]]:
    sample_rows: list[dict[str, object]] = []
    for locality in localities:
        locality_sample_record_ids = locality.get("sample_record_ids", [])
        if not isinstance(locality_sample_record_ids, list):
            raise ValueError("country locality sample membership is malformed")
        for sample_id in locality_sample_record_ids:
            if not isinstance(sample_id, str) or sample_id not in sample_lookup:
                raise ValueError("country locality sample identity is unresolved")
            sample = sample_lookup[sample_id]
            project_accession = sample.get("project_accession")
            projects = locality.get("project_accessions")
            if (
                not isinstance(project_accession, str)
                or not project_accession.strip()
                or not _sample_locality_token(sample)
                or not isinstance(projects, list)
                or project_accession not in projects
                or sample.get("species_latin_name")
                != locality.get("species_latin_name")
                or _sample_locality_token(sample) != locality.get("site_record_id")
            ):
                raise ValueError("country locality sample ownership differs")
            chronology = _as_mapping(sample.get("chronology"))
            identity = _as_mapping(sample.get("identity"))
            paper_title = source_text_or_empty(sample.get("publication"))
            paper_doi = source_text_or_empty(sample.get("paper_doi"))
            if not (paper_title or paper_doi) and project_accession == locality.get(
                "project_accession"
            ):
                paper_title = source_text_or_empty(locality.get("paper_title") or "")
                paper_doi = source_text_or_empty(locality.get("paper_doi"))
            # Country sample rows use the admitted locality coordinate claim. A
            # normalized sample coordinate has no independently bound locator here.
            latitude = source_text_or_empty(locality.get("latitude_text") or "")
            longitude = source_text_or_empty(locality.get("longitude_text") or "")
            if not (latitude and longitude):
                latitude = longitude = ""
            sample_rows.append(
                {
                    "country": country,
                    "species_latin_name": source_text_or_empty(
                        locality.get("species_latin_name")
                    ),
                    "species_common_name": source_text_or_empty(
                        locality.get("species_common_name")
                    ),
                    "animal_scope": source_text_or_empty(locality.get("animal_scope")),
                    "source_native_tax_id": source_text_or_empty(
                        sample.get("source_native_tax_id")
                    ),
                    "source_native_scientific_name": source_text_or_empty(
                        sample.get("source_native_scientific_name")
                    ),
                    "taxon_alignment_status": source_text_or_empty(
                        sample.get("taxon_alignment_status")
                    ),
                    "sample_record_id": sample_id,
                    "sample_group_id": source_text_or_empty(
                        sample.get("group_id")
                        or sample.get("master_id")
                        or project_accession
                    ),
                    "sample_namespace": source_text_or_empty(identity.get("namespace")),
                    "feature_id": source_text_or_empty(locality.get("feature_id")),
                    "evidence_row_id": source_text_or_empty(
                        locality.get("evidence_row_id")
                    ),
                    "site_record_id": source_text_or_empty(
                        locality.get("site_record_id")
                    ),
                    "project_accession": project_accession,
                    "paper_title": paper_title,
                    "paper_doi": paper_doi,
                    "supplementary_source": source_text_or_empty(
                        sample.get("supplementary_source")
                    ),
                    "locality": source_text_or_empty(
                        sample.get("locality") or locality.get("locality")
                    ),
                    "country_assignment_confidence": source_text_or_empty(
                        locality.get("country_assignment_confidence")
                    ),
                    "country_assignment_reason": source_text_or_empty(
                        locality.get("country_assignment_reason")
                    ),
                    "coordinate_basis": source_text_or_empty(
                        locality.get("coordinate_basis")
                    ),
                    "coordinate_confidence": source_text_or_empty(
                        locality.get("coordinate_confidence")
                    ),
                    "source_locator": source_text_or_empty(
                        locality.get("source_locator")
                    ),
                    "source_support_status": source_text_or_empty(
                        locality.get("source_support_status")
                    ),
                    "sample_evidence_status": source_text_or_empty(
                        sample.get("sample_evidence_status")
                    ),
                    "sample_lineage_path": source_text_or_empty(
                        sample.get("sample_lineage_path")
                    ),
                    "sample_lineage_locator": source_text_or_empty(
                        sample.get("sample_lineage_locator")
                    ),
                    "sample_lineage_excerpt": source_text_or_empty(
                        sample.get("sample_lineage_excerpt")
                    ),
                    "site_evidence_path": source_text_or_empty(
                        locality.get("source_artifact_path")
                    ),
                    "site_evidence_kind": source_text_or_empty(
                        locality.get("source_artifact_kind")
                    ),
                    "site_evidence_locator": source_text_or_empty(
                        locality.get("source_locator")
                    ),
                    "site_evidence_text": source_text_or_empty(
                        locality.get("exact_source_text")
                    ),
                    "time_label": source_text_or_empty(
                        chronology.get("original_text") or locality.get("time_label")
                    ),
                    "chronology_evidence_class": source_text_or_empty(
                        chronology.get("evidence_class")
                        or locality.get("chronology_evidence_class")
                    ),
                    "chronology_precision_posture": source_text_or_empty(
                        chronology.get("precision_posture")
                        or locality.get("chronology_precision_posture")
                    ),
                    "chronology_normalization_status": source_text_or_empty(
                        sample.get("chronology_normalization_status")
                    ),
                    "chronology_provenance_path": source_text_or_empty(
                        sample.get("chronology_provenance_path")
                    ),
                    "chronology_provenance_kind": source_text_or_empty(
                        sample.get("chronology_provenance_kind")
                    ),
                    "chronology_provenance_locator": source_text_or_empty(
                        sample.get("chronology_provenance_locator")
                    ),
                    "chronology_provenance_text": source_text_or_empty(
                        sample.get("chronology_provenance_text")
                    ),
                    "inclusion_status": source_text_or_empty(
                        sample.get("inclusion_status")
                    ),
                    "inclusion_note": source_text_or_empty(
                        sample.get("inclusion_note")
                    ),
                    "sample_basis": source_text_or_empty(sample.get("sample_basis")),
                    "latitude_text": latitude,
                    "longitude_text": longitude,
                    "coordinate_claim_owner": "locality",
                    "coordinate_provenance_path": source_text_or_empty(
                        locality.get("coordinate_source_artifact_path")
                    ),
                    "coordinate_provenance_locator": source_text_or_empty(
                        locality.get("coordinate_source_locator")
                    ),
                    "coordinate_provenance_note": source_text_or_empty(
                        locality.get("coordinate_support_gap_note")
                    ),
                }
            )
    sample_rows.sort(
        key=lambda row: (
            str(row["species_latin_name"]),
            str(row["project_accession"]),
            str(row["sample_record_id"]),
        )
    )
    return sample_rows


def load_country_sample_lookup(data_root: Path) -> dict[str, dict[str, object]]:
    """Read materialized records for a filesystem-backed country report.

    The selected-input reader additionally validates the captured species and
    locality inventory. Both paths verify ownership when projecting a member.
    """
    lookup: dict[str, dict[str, object]] = {}
    species_root = adna_species_dir(Path(data_root))
    for sample_path in sorted(species_root.glob("*/normalized/sample_records.json")):
        payload = json.loads(sample_path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or not isinstance(
            payload.get("samples"), list
        ):
            raise ValueError("country animal sample inventory is malformed")
        for row in payload["samples"]:
            if not isinstance(row, dict):
                raise ValueError("country animal sample row is malformed")
            identity = _as_mapping(row.get("identity"))
            token = identity.get("stable_token")
            if not isinstance(token, str) or not token.strip():
                raise ValueError("country animal sample identity is missing or invalid")
            stable_token = token.strip()
            if stable_token in lookup:
                raise ValueError(
                    f"duplicate animal sample stable token: {stable_token}"
                )
            lookup[stable_token] = row
    return lookup


def load_selected_animal_sample_lookup(
    inputs: AnimalPointInputs,
) -> tuple[dict[str, dict[str, object]], dict[str, str]]:
    """Use held animal-species bytes; do not claim global sample completeness."""
    species = {
        item.slug: item.latin_name
        for item in build_species_support_matrix()
        if item.latin_name != "Homo sapiens"
    }
    if set(species) != set(inputs.buffers):
        raise ValueError("selected animal sample species inventory differs")
    lookup: dict[str, dict[str, object]] = {}
    owners: dict[str, str] = {}
    for slug in sorted(species):
        body = inputs.read(slug, "normalized/sample_records.json")
        if body is None:
            continue
        payload = json.loads(body)
        if not isinstance(payload, dict) or not isinstance(
            payload.get("samples"), list
        ):
            raise ValueError("selected animal sample inventory is malformed")
        sample_rows = payload["samples"]
        if any(not isinstance(row, dict) for row in sample_rows):
            raise ValueError("selected animal sample row is malformed")
        _require_selected_locality_projects(inputs, slug, sample_rows)
        for row in sample_rows:
            identity = row.get("identity")
            token = identity.get("stable_token") if isinstance(identity, dict) else None
            if (
                not isinstance(token, str)
                or not token.strip()
                or token != token.strip()
            ):
                raise ValueError(
                    "selected animal sample identity is missing or invalid"
                )
            if token in lookup:
                raise ValueError("selected animal sample identity is duplicated")
            lookup[token] = row
            owners[token] = species[slug]
    return lookup, owners


def _require_selected_locality_projects(
    inputs: AnimalPointInputs, slug: str, sample_rows: list[dict[str, object]]
) -> None:
    """Reconcile locality/project identities for atlas-eligible status rows."""
    admitted = _atlas_admitted_sample_rows(tuple(sample_rows))
    if not admitted:
        return
    body = inputs.read(slug, "normalized/locality_summaries.json")
    if body is None:
        raise ValueError("selected animal locality source is unavailable")
    document = json.loads(body)
    if not isinstance(document, dict) or not isinstance(
        document.get("localities"), list
    ):
        raise ValueError("selected animal locality inventory is malformed")
    localities: dict[str, list[dict[str, object]]] = {}
    for row in document["localities"]:
        if not isinstance(row, dict):
            raise ValueError("selected animal locality row is malformed")
        identity = row.get("identity")
        token = identity.get("stable_token") if isinstance(identity, dict) else None
        if isinstance(token, str) and token.strip():
            localities.setdefault(token.strip(), []).append(row)
    for sample in admitted:
        token = _sample_locality_token(sample)
        candidates = localities.get(token, [])
        if not candidates:
            raise ValueError("selected animal locality identity is unresolved")
        source_project = sample.get("project_accession")
        if not isinstance(source_project, str) or not source_project.strip():
            raise ValueError("selected animal sample project identity is invalid")
        project = source_project.strip()
        for row in candidates:
            declared = row.get("project_accessions")
            if (
                not isinstance(declared, list)
                or not declared
                or any(
                    not isinstance(item, str) or not item.strip() for item in declared
                )
            ):
                raise ValueError(
                    "selected animal locality project identities are invalid"
                )
        matches = [
            row
            for row in candidates
            if isinstance(declared := row.get("project_accessions"), list)
            and project in declared
        ]
        if not matches:
            raise ValueError("selected animal locality project identity differs")
        if len(matches) != 1:
            raise ValueError("selected animal locality project identity is ambiguous")


def require_selected_sample_owners(
    localities: list[dict[str, object]],
    owners: Mapping[str, str],
    lookup: Mapping[str, dict[str, object]],
) -> None:
    """Refuse missing or cross-species identities before fallback projection."""
    for locality in localities:
        species = locality.get("species_latin_name")
        ids = locality.get("sample_record_ids")
        if not isinstance(species, str) or not isinstance(ids, list) or not ids:
            raise ValueError("selected animal locality ownership is missing")
        for token in ids:
            if not isinstance(token, str) or owners.get(token) != species:
                raise ValueError("selected animal sample ownership is unresolved")
            sample = lookup.get(token)
            if sample is not None and str(
                sample.get("inclusion_status", "")
            ).strip() == ("sample_context_blocked"):
                raise ValueError("selected animal sample context is blocked")
            if sample is None or sample.get("species_latin_name") != species:
                raise ValueError("selected animal sample species identity differs")


def _as_mapping(value: object) -> Mapping[str, object]:
    if isinstance(value, dict):
        return value
    return {}
