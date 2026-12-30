from __future__ import annotations

from collections.abc import Set
from dataclasses import dataclass, field
from typing import NamedTuple

from .projects import locality_projects


class _Reference(NamedTuple):
    doi: str
    title: str
    year: int | str
    journal: str


@dataclass
class _CitationAccumulator:
    species_latin_name: str
    species_common_name: object
    animal_scope: object
    project_accession: str
    references: set[_Reference] = field(default_factory=set)
    assignment_confidences: set[str] = field(default_factory=set)
    sample_row_ids: set[str] = field(default_factory=set)
    locality_row_ids: set[str] = field(default_factory=set)
    supplementary_support: set[str] = field(default_factory=set)
    source_posture: set[str] = field(default_factory=set)


def _record_reference(row: dict[str, object], current: _CitationAccumulator) -> None:
    doi = str(row.get("paper_doi") or "").strip().casefold()
    title = str(row.get("paper_title") or "").strip()
    if doi or title:
        year = row.get("publication_year")
        current.references.add(
            _Reference(
                doi,
                title,
                year if type(year) is int else str(year or "").strip(),
                str(row.get("journal_title") or "").strip(),
            )
        )


def _single_text(values: set[str]) -> str:
    return next(iter(values)) if len(values) == 1 else ""


def _single_year(values: Set[int | str]) -> int | str:
    return next(iter(values)) if len(values) == 1 else ""


def _resolved_reference(current: _CitationAccumulator) -> _Reference:
    references = current.references
    dois = {item.doi for item in references if item.doi}
    doi_titles = {
        item.title.casefold() for item in references if item.doi and item.title
    }
    unresolved_titles = {
        item.title.casefold() for item in references if not item.doi and item.title
    }
    if (
        len(dois) > 1
        or (dois and unresolved_titles - doi_titles)
        or (not dois and len(unresolved_titles) > 1)
    ):
        current.source_posture.add("conflicting_paper_references")
        return _Reference("", "", "", "")

    qualified = [item for item in references if item.doi or not dois]
    titles = {item.title for item in qualified if item.title}
    years = {item.year for item in qualified if item.year}
    journals = {item.journal for item in qualified if item.journal}
    if any(len(values) > 1 for values in (titles, years, journals)):
        current.source_posture.add("conflicting_paper_metadata")
    return _Reference(
        _single_text(dois),
        _single_text(titles),
        _single_year(years),
        _single_text(journals),
    )


def build_citation_rows(
    country: str,
    localities: list[dict[str, object]],
    sample_rows: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Project one citation row per supported species/project, with explicit ambiguity."""
    grouped: dict[tuple[str, str], _CitationAccumulator] = {}
    for row in localities:
        species = str(row["species_latin_name"])
        for project in locality_projects(row):
            current = grouped.setdefault(
                (species, project),
                _CitationAccumulator(
                    species, row["species_common_name"], row["animal_scope"], project
                ),
            )
            current.locality_row_ids.add(str(row["site_record_id"]))
            confidence = str(row.get("country_assignment_confidence") or "").strip()
            if confidence:
                current.assignment_confidences.add(confidence)
            if project != row.get("project_accession"):
                continue
            _record_reference(row, current)
            supplementary_sources = row.get("supplementary_sources", [])
            if isinstance(supplementary_sources, list):
                current.supplementary_support.update(
                    source.strip()
                    for source in supplementary_sources
                    if isinstance(source, str) and source.strip()
                )
            source_status = str(row.get("source_support_status") or "").strip()
            if source_status:
                current.source_posture.add(source_status)
    for row in sample_rows:
        key = (str(row["species_latin_name"]), str(row["project_accession"]))
        sample_accumulator = grouped.get(key)
        if sample_accumulator is None:
            raise ValueError("country sample citation project has no locality support")
        sample_accumulator.sample_row_ids.add(str(row["sample_record_id"]))
        _record_reference(row, sample_accumulator)
        supplementary_source = str(row.get("supplementary_source") or "").strip()
        if supplementary_source:
            sample_accumulator.supplementary_support.add(supplementary_source)
    return [_as_output_row(country, row) for _, row in sorted(grouped.items())]


def _as_output_row(country: str, row: _CitationAccumulator) -> dict[str, object]:
    reference = _resolved_reference(row)
    return {
        "country": country,
        "species_latin_name": row.species_latin_name,
        "species_common_name": row.species_common_name,
        "animal_scope": row.animal_scope,
        "project_accession": row.project_accession,
        "paper_title": reference.title,
        "paper_doi": reference.doi,
        "publication_year": reference.year,
        "journal_title": reference.journal,
        "country_assignment_confidence": "; ".join(sorted(row.assignment_confidences)),
        "sample_row_ids": sorted(row.sample_row_ids),
        "locality_row_ids": sorted(row.locality_row_ids),
        "sample_row_count": len(row.sample_row_ids),
        "locality_row_count": len(row.locality_row_ids),
        "supplementary_support": "; ".join(sorted(row.supplementary_support)),
        "source_posture": "; ".join(sorted(row.source_posture)),
    }
