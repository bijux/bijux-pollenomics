"""In-memory fieldwork scoring for an explicit selected animal population."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from bijux_pollenomics.reporting.adna.country_outputs.models import (
    CountryAnimalOutputBundle,
)

from ..models import DEFAULT_LAKE_EVIDENCE_RADII_KM
from .animal_scope import (
    SelectedAtlasLocalitySummary,
    require_selected_radii,
    select_animal_scope,
)
from .orchestration import build_sweden_lake_evidence_richness_report


@dataclass(frozen=True)
class SelectedAnimalScopeReport:
    """In-memory result incompatible with legacy report publication APIs.

    Selected inputs and their source execution are not authenticated. Input
    reads outside the point capture are not atomic. This is not a public report.
    """

    report_schema: str
    source_inventory: dict[str, object]
    scope_counts: dict[str, dict[str, int]]
    atlas_locality_accounting: SelectedAtlasLocalitySummary
    context_methodology: dict[str, object]
    radii_km: tuple[int, ...]
    candidate_count: int
    candidate_scores: tuple[dict[str, object], ...]


def build_selected_animal_scope_report(
    *,
    context_root: Path,
    source_data_root: Path,
    animal_bundle: CountryAnimalOutputBundle,
    point_input_inventory: Mapping[str, Mapping[str, str | None] | None],
    human_localities: Iterable[object],
    radii_km: Sequence[int] = DEFAULT_LAKE_EVIDENCE_RADII_KM,
) -> SelectedAnimalScopeReport:
    """Score only declared domestic animals for selected inputs in memory."""
    if animal_bundle.country.strip().casefold() != "sweden":
        raise ValueError("selected animal report requires a Sweden bundle")
    radii = require_selected_radii(radii_km)
    selected = select_animal_scope(
        animal_bundle=animal_bundle,
        source_data_root=source_data_root,
        point_input_inventory=point_input_inventory,
    )
    report = build_sweden_lake_evidence_richness_report(
        context_root=context_root,
        human_localities=human_localities,
        animal_localities=selected.domestic,
        radii_km=radii,
    )
    return SelectedAnimalScopeReport(
        report_schema="sweden-lake-evidence-richness-selected-animal.v1",
        source_inventory=selected.source_inventory,
        scope_counts=selected.scope_counts,
        atlas_locality_accounting=selected.atlas_locality_accounting,
        context_methodology=report.methodology,
        radii_km=report.radii_km,
        candidate_count=report.candidate_count,
        candidate_scores=tuple(item.as_dict() for item in report.assessments),
    )
