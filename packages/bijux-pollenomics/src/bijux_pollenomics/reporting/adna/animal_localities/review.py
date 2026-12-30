"""Species-owned dataset and project review loading for animal atlas rows."""

from __future__ import annotations

import json
from pathlib import Path

from ....adna.domain.source_text import required_source_text, source_text_or_empty
from ....adna.governance.atlas_candidates.point_inputs import read_point_file


def _load_dataset_review(species_root: Path) -> dict[str, object]:
    payload = json.loads(_required_review(species_root, "reports/support_summary.json"))
    review = payload.get("dataset_review", {})
    if not isinstance(review, dict):
        raise ValueError(f"Dataset review missing for {species_root}")
    return review


def _load_review_lookup(species_root: Path) -> dict[str, dict[str, str]]:
    payload = json.loads(_required_review(species_root, "review/species_review.json"))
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
            lookup[accession] = {
                "support_class": source_text_or_empty(row.get("support_class")),
                "reason": source_text_or_empty(row.get("reason")),
                "paper_title": _optional_str(row.get("paper_title")) or "",
                "paper_doi": _optional_str(row.get("paper_doi")) or "",
                "nordic_relevance": source_text_or_empty(row.get("nordic_relevance")),
                "nordic_relevance_reason": source_text_or_empty(
                    row.get("nordic_relevance_reason")
                ),
            }
    return lookup


def _optional_str(value: object) -> str | None:
    text = source_text_or_empty(value).strip()
    return text or None


def _required_review(species_root: Path, relative: str) -> str:
    raw = read_point_file(species_root, relative)
    if raw is None:
        raise FileNotFoundError(species_root / relative)
    return raw.decode("utf-8")
