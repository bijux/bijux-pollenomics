from __future__ import annotations

import json
from pathlib import Path
from typing import cast

from bijux_pollenomics.adna.domain.models.vocabularies import (
    ADNA_APPROXIMATE_COORDINATE_CONFIDENCE,
)

from ...models import CountryReport


def _load_country_payloads(
    country_reports: tuple[CountryReport, ...],
    country_output_dirs: tuple[Path, ...],
) -> list[dict[str, object]]:
    by_dir = {path.name: path for path in country_output_dirs}
    payloads: list[dict[str, object]] = []
    for report in country_reports:
        country_dir = by_dir.get(report.output_dir.name)
        if country_dir is None:
            continue
        summary_path = (
            country_dir
            / f"{country_dir.name}_animal_adna_{report.version}_summary.json"
        )
        if not summary_path.is_file():
            continue
        payload = json.loads(summary_path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            payloads.append(payload)
    return payloads


def _build_country_species_coverage(
    country_payloads: list[dict[str, object]],
) -> dict[str, object]:
    rows: list[dict[str, object]] = []
    published_keys: set[tuple[str, str, str]] = set()
    for payload in country_payloads:
        species_rows = payload.get("species_rows", [])
        if not isinstance(species_rows, list):
            raise ValueError("Country coverage species rows must be a list")
        known_keys: set[tuple[str, str, str]] = set()
        for row in species_rows:
            if not isinstance(row, dict):
                raise ValueError("Country coverage species row must be an object")
            key = _scope_key(row, payload.get("country"))
            if (
                key[0] != payload.get("country")
                or key in known_keys
                or key in published_keys
            ):
                raise ValueError(
                    "Country coverage species identity is missing or duplicated"
                )
            known_keys.add(key)
            published_keys.add(key)
        sample_rows = payload.get("sample_rows", [])
        if not isinstance(sample_rows, list):
            raise ValueError("Country coverage sample rows must be a list")
        sample_counts: dict[tuple[str, str, str], int] = {}
        direct_counts: dict[tuple[str, str, str], int] = {}
        geocoded_counts: dict[tuple[str, str, str], int] = {}
        unresolved_counts: dict[tuple[str, str, str], int] = {}
        sample_lineage_counts: dict[tuple[str, str, str], int] = {}
        site_evidence_counts: dict[tuple[str, str, str], int] = {}
        chronology_provenance_counts: dict[tuple[str, str, str], int] = {}
        coordinate_provenance_counts: dict[tuple[str, str, str], int] = {}
        exact_coordinate_counts: dict[tuple[str, str, str], int] = {}
        approximate_coordinate_counts: dict[tuple[str, str, str], int] = {}
        for sample_row in sample_rows:
            if not isinstance(sample_row, dict):
                raise ValueError("Country coverage sample row must be an object")
            scope_key = _scope_key(sample_row, payload.get("country"))
            if scope_key not in known_keys:
                raise ValueError(
                    "Country coverage sample has no matching species scope"
                )
            sample_counts[scope_key] = sample_counts.get(scope_key, 0) + 1
            if _has_evidence_path(sample_row.get("sample_lineage_path")):
                sample_lineage_counts[scope_key] = (
                    sample_lineage_counts.get(scope_key, 0) + 1
                )
            if _has_evidence_path(sample_row.get("site_evidence_path")):
                site_evidence_counts[scope_key] = (
                    site_evidence_counts.get(scope_key, 0) + 1
                )
            if _has_evidence_path(sample_row.get("chronology_provenance_path")):
                chronology_provenance_counts[scope_key] = (
                    chronology_provenance_counts.get(scope_key, 0) + 1
                )
            if _has_evidence_path(sample_row.get("coordinate_provenance_path")):
                coordinate_provenance_counts[scope_key] = (
                    coordinate_provenance_counts.get(scope_key, 0) + 1
                )
            coordinate_basis = str(sample_row.get("coordinate_basis", ""))
            if coordinate_basis in {
                "direct_published_coordinates",
                "supplementary_proximal_site_coordinates",
                "supplementary_table_coordinates",
                "archive_coordinates",
            }:
                direct_counts[scope_key] = direct_counts.get(scope_key, 0) + 1
            if coordinate_basis in {"named_site_geocoding", "named_site_geocoded"}:
                geocoded_counts[scope_key] = geocoded_counts.get(scope_key, 0) + 1
            coordinate_confidence = str(sample_row.get("coordinate_confidence", ""))
            if coordinate_confidence == "exact":
                exact_coordinate_counts[scope_key] = (
                    exact_coordinate_counts.get(scope_key, 0) + 1
                )
            if coordinate_confidence in ADNA_APPROXIMATE_COORDINATE_CONFIDENCE:
                approximate_coordinate_counts[scope_key] = (
                    approximate_coordinate_counts.get(scope_key, 0) + 1
                )
            if str(sample_row.get("inclusion_status", "")) == "sample_context_blocked":
                unresolved_counts[scope_key] = unresolved_counts.get(scope_key, 0) + 1
        for row in cast(list[object], species_rows):
            if not isinstance(row, dict):
                continue
            scope_key = _scope_key(row, payload.get("country"))
            rows.append(
                {
                    **row,
                    "country": scope_key[0],
                    "sample_row_count": sample_counts.get(scope_key, 0),
                    "direct_coordinate_sample_count": direct_counts.get(scope_key, 0),
                    "geocoded_coordinate_sample_count": geocoded_counts.get(
                        scope_key, 0
                    ),
                    "unresolved_sample_count": unresolved_counts.get(scope_key, 0),
                    "sample_lineage_backed_sample_count": sample_lineage_counts.get(
                        scope_key, 0
                    ),
                    "site_evidence_backed_sample_count": site_evidence_counts.get(
                        scope_key, 0
                    ),
                    "chronology_provenance_backed_sample_count": (
                        chronology_provenance_counts.get(scope_key, 0)
                    ),
                    "coordinate_provenance_backed_sample_count": (
                        coordinate_provenance_counts.get(scope_key, 0)
                    ),
                    "exact_coordinate_sample_count": exact_coordinate_counts.get(
                        scope_key, 0
                    ),
                    "approximate_coordinate_sample_count": (
                        approximate_coordinate_counts.get(scope_key, 0)
                    ),
                }
            )
    rows.sort(
        key=lambda row: (
            str(row["country"]),
            str(row["species_latin_name"]),
            str(row.get("animal_scope", "")),
        )
    )
    return {
        "schema_version": "animal-country-species-coverage.v2",
        "rows": rows,
    }


def _scope_key(row: dict[str, object], country: object) -> tuple[str, str, str]:
    values = (
        row.get("country", country),
        row.get("species_latin_name"),
        row.get("animal_scope"),
    )
    if any(not isinstance(value, str) or not value.strip() for value in values):
        raise ValueError("Country coverage species identity is missing or duplicated")
    return cast(tuple[str, str, str], values)


def _has_evidence_path(value: object) -> bool:
    if value is None:
        return False
    if not isinstance(value, str):
        raise ValueError("Country coverage evidence path must be text")
    return bool(value.strip())
