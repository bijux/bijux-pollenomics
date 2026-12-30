"""In-memory comparison of existing scores under declared animal scope."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import TypedDict

from bijux_pollenomics.adna.domain.locality import (
    mapping_sample_chronologies,
    mapping_sample_intervals,
)
from bijux_pollenomics.adna.governance.atlas_candidates.accounting import (
    ATLAS_LOCALITY_STAGES,
    CapturedAtlasLocalityAccounting,
)
from bijux_pollenomics.adna.governance.atlas_candidates.point_inputs import (
    AnimalPointInputs,
    capture_animal_point_inputs,
    use_animal_point_inputs,
)
from bijux_pollenomics.collection.contracts.models import ContextPointRecord
from bijux_pollenomics.reporting.adna.country_outputs.models import (
    CountryAnimalOutputBundle,
)
from bijux_pollenomics.reporting.adna.country_outputs.service import (
    build_selected_country_animal_output_bundle,
)

from ..models import (
    _SVAR_AGGREGATE_RADIUS_WEIGHTS,
    LakeEvidenceCandidate,
    _DensityCell,
    _PointEvidence,
)
from ..temporal import _extract_animal_points
from .policies import (
    _svar_aggregate_tiebreaker,
    _svar_band_tiebreaker,
    _svar_total_score,
)
from .ranking import _build_candidate_score_rows, _rank_candidate_score_rows


@dataclass(frozen=True)
class SelectedAnimalScope:
    """Caller-selected input comparison; neither source nor execution is authenticated."""

    domestic: tuple[dict[str, object], ...]
    scope_counts: dict[str, dict[str, int]]
    source_inventory: dict[str, object]
    atlas_locality_accounting: SelectedAtlasLocalitySummary


class SelectedAtlasLocalitySummary(TypedDict):
    """First decisions for selected global inputs, separate from country rows."""

    posture: str
    locality_occurrences: int
    first_decision_counts: dict[str, int]
    locality_source_counts: dict[str, int]
    atlas_emitted_rows: int
    projection_country: str
    country_projected_rows: int
    not_projected_to_country_rows: int


def _summarize_atlas_localities(
    accounting: CapturedAtlasLocalityAccounting,
    country_bundle: CountryAnimalOutputBundle,
    inputs: AnimalPointInputs,
) -> SelectedAtlasLocalitySummary:
    decisions = accounting.decisions
    occurrences = [(row.species_slug, row.occurrence_index) for row in decisions]
    expected_occurrences: set[tuple[str, int]] = set()
    expected_sources: dict[str, str] = {}
    for slug, files in inputs.buffers.items():
        if files is None:
            expected_sources[slug] = "species_absent"
            continue
        body = files["normalized/locality_summaries.json"]
        if body is None:
            expected_sources[slug] = "file_absent"
            continue
        payload = json.loads(body)
        if not isinstance(payload, dict) or not isinstance(
            payload.get("localities"), list
        ):
            raise ValueError("selected atlas locality source is malformed")
        expected_sources[slug] = "present"
        expected_occurrences.update(
            (slug, i) for i in range(len(payload["localities"]))
        )
    atlas_ids = [row.evidence_row_id for row in accounting.rows]
    admitted_ids = [row.evidence_row_id for row in decisions if row.stage == "admitted"]
    country_ids = [row.get("evidence_row_id") for row in country_bundle.localities]
    if (
        len(occurrences) != len(set(occurrences))
        or set(occurrences) != expected_occurrences
        or dict(accounting.locality_sources) != expected_sources
        or accounting.input_identity != inputs.identity()
        or any(
            type(row.occurrence_index) is not int
            or row.occurrence_index < 0
            or type(row.stage) is not str
            or row.stage not in ATLAS_LOCALITY_STAGES
            or (row.stage != "admitted" and row.evidence_row_id is not None)
            for row in decisions
        )
        or len(atlas_ids) != len(set(atlas_ids))
        or len(admitted_ids) != len(set(admitted_ids))
        or set(atlas_ids) != set(admitted_ids)
        or len(country_ids) != len(set(country_ids))
        or not set(country_ids) <= set(atlas_ids)
    ):
        raise ValueError("selected atlas locality accounting is inconsistent")
    return {
        "posture": "selected_atlas_first_decision_not_scientific_admission",
        "locality_occurrences": len(decisions),
        "first_decision_counts": dict(
            sorted(Counter(row.stage for row in decisions).items())
        ),
        "locality_source_counts": dict(
            sorted(Counter(accounting.locality_sources.values()).items())
        ),
        "atlas_emitted_rows": len(atlas_ids),
        "projection_country": country_bundle.country,
        "country_projected_rows": len(country_ids),
        "not_projected_to_country_rows": len(atlas_ids) - len(country_ids),
    }


def require_selected_radii(radii_km: Sequence[int]) -> tuple[int, ...]:
    """Require ordered, unique, supported integer radii for selected scoring."""
    radii = tuple(radii_km)
    if not radii:
        raise ValueError("selected scoring requires at least one radius")
    if any(
        type(r) is not int or r not in _SVAR_AGGREGATE_RADIUS_WEIGHTS for r in radii
    ):
        raise ValueError("unsupported SVAR radius")
    if any(left >= right for left, right in zip(radii, radii[1:], strict=False)):
        raise ValueError("SVAR radii must be unique and ordered")
    return radii


def select_animal_scope(
    *,
    animal_bundle: CountryAnimalOutputBundle,
    source_data_root: Path,
    point_input_inventory: Mapping[str, Mapping[str, str | None] | None],
) -> SelectedAnimalScope:
    """Select source-corresponding domestic rows for in-memory comparison."""
    try:
        captured = capture_animal_point_inputs(source_data_root, point_input_inventory)
    except FileNotFoundError as exc:
        raise ValueError("animal point source inventory is unavailable") from exc
    with use_animal_point_inputs(captured, source_data_root):
        canonical, accounting = build_selected_country_animal_output_bundle(
            data_root=source_data_root,
            country=animal_bundle.country,
            version=animal_bundle.version,
            generated_on=animal_bundle.generated_on,
            inputs=captured,
        )
    if animal_bundle != canonical:
        raise ValueError("animal bundle differs from selected source")
    if len(animal_bundle.localities) != len(animal_bundle.fieldwork_localities):
        raise ValueError("animal evidence populations differ")

    scopes = (
        "domesticated_core",
        "wild_or_progenitor_context",
        "comparator",
        "unknown",
    )
    counts = {
        scope: {"localities": 0, "samples": 0, "numeric_samples": 0} for scope in scopes
    }
    domestic: list[dict[str, object]] = []
    evidence_ids: set[str] = set()
    owners: set[str] = set()
    for original, enriched in zip(
        animal_bundle.localities, animal_bundle.fieldwork_localities, strict=True
    ):
        if {
            k: v
            for k, v in enriched.items()
            if k not in {"sample_ids", "sample_chronologies"}
        } != original:
            raise ValueError("animal evidence row changed")
        identity = enriched.get("evidence_row_id")
        if not isinstance(identity, str) or not identity or identity in evidence_ids:
            raise ValueError("animal evidence identities must be unique")
        evidence_ids.add(identity)
        latitude, longitude = enriched.get("latitude"), enriched.get("longitude")
        if (
            isinstance(latitude, bool)
            or not isinstance(latitude, (int, float))
            or not math.isfinite(latitude)
            or not -90 <= latitude <= 90
            or isinstance(longitude, bool)
            or not isinstance(longitude, (int, float))
            or not math.isfinite(longitude)
            or not -180 <= longitude <= 180
        ):
            raise ValueError("animal evidence coordinates are invalid")
        if "sample_ids" not in enriched or "sample_chronologies" not in enriched:
            raise ValueError("sample ownership is unavailable")
        try:
            support = mapping_sample_chronologies(enriched)
        except (TypeError, ValueError) as exc:
            raise ValueError("sample ownership is inconsistent") from exc
        ids = enriched["sample_ids"]
        if (
            not isinstance(ids, list)
            or not ids
            or {s.sample_id for s in support} != set(ids)
        ):
            raise ValueError("sample ownership is incomplete")
        if owners.intersection(ids):
            raise ValueError("sample ownership is duplicated")
        owners.update(ids)
        scope = enriched.get("animal_scope")
        scope_key = scope if scope in scopes[:3] else "unknown"
        counts[scope_key]["localities"] += 1
        counts[scope_key]["samples"] += len(ids)
        counts[scope_key]["numeric_samples"] += len(mapping_sample_intervals(enriched))
        if scope_key == "domesticated_core":
            domestic.append(enriched)

    source_inventory = {
        "posture": "caller_declared_selected_point_inputs_only",
        "sample_lookup_scope": "captured_animal_species_only",
        "global_sample_uniqueness": "not_checked",
        "species_present": sum(rows is not None for rows in captured.buffers.values()),
        "species_absent": sum(rows is None for rows in captured.buffers.values()),
        "files_present": sum(
            body is not None
            for rows in captured.buffers.values()
            if rows is not None
            for body in rows.values()
        ),
        "files_absent": sum(
            body is None
            for rows in captured.buffers.values()
            if rows is not None
            for body in rows.values()
        ),
    }
    summary = _summarize_atlas_localities(accounting, canonical, captured)
    return SelectedAnimalScope(tuple(domestic), counts, source_inventory, summary)


def score_animal_scope_sensitivity(
    *,
    candidates: Sequence[LakeEvidenceCandidate],
    radii_km: tuple[int, ...],
    animal_bundle: CountryAnimalOutputBundle,
    source_data_root: Path,
    point_input_inventory: Mapping[str, Mapping[str, str | None] | None],
    human_points: Sequence[_PointEvidence],
    sead_points: Sequence[ContextPointRecord],
    raa_cells: Sequence[_DensityCell],
    raa_density_admitted: bool,
    pollen_points: Sequence[ContextPointRecord],
    pollen_lake_owners: Sequence[tuple[str, ContextPointRecord]] | None = None,
) -> dict[str, object]:
    """Compare existing SVAR scores, returning aggregates without source details.

    Callers supply the candidate population and all non-animal context; scores
    depend on that population. The historical input is shown separately;
    the scope comparison uses enriched supports in both alternatives. This does
    not authenticate inputs or establish source execution, date membership,
    domestication, or a registry ranking. The caller-declared selected point
    inventory is not complete source authentication; the country sample lookup
    reads outside the capture, so source rereads are not atomic.
    """
    radii_km = require_selected_radii(radii_km)
    selection = select_animal_scope(
        animal_bundle=animal_bundle,
        source_data_root=source_data_root,
        point_input_inventory=point_input_inventory,
    )
    if not candidates:
        raise ValueError("candidate population is required")
    tokens = [candidate.lake_token for candidate in candidates]
    if any(not token for token in tokens) or len(set(tokens)) != len(tokens):
        raise ValueError("candidate identities must be unique")
    if any(
        isinstance(candidate.latitude, bool)
        or isinstance(candidate.longitude, bool)
        or not math.isfinite(candidate.latitude)
        or not -90 <= candidate.latitude <= 90
        or not math.isfinite(candidate.longitude)
        or not -180 <= candidate.longitude <= 180
        for candidate in candidates
    ):
        raise ValueError("candidate coordinates are invalid")
    candidate_index = {token: index for index, token in enumerate(tokens)}

    def evaluate(localities: Sequence[dict[str, object]]) -> list[dict[str, object]]:
        rows = _build_candidate_score_rows(
            candidates=candidates,
            radii_km=radii_km,
            human_points=human_points,
            animal_points=_extract_animal_points(localities),
            sead_points=sead_points,
            raa_cells=raa_cells,
            raa_density_admitted=raa_density_admitted,
            aggregate_radius_weights=_SVAR_AGGREGATE_RADIUS_WEIGHTS,
            total_score_policy=_svar_total_score,
            pollen_points=pollen_points,
            pollen_lake_owners=pollen_lake_owners,
        )
        ranked = _rank_candidate_score_rows(
            rows,
            radii_km=radii_km,
            band_tiebreaker=_svar_band_tiebreaker,
            aggregate_tiebreaker=_svar_aggregate_tiebreaker,
            priority_before_score=True,
        )
        return [
            {
                "candidate_index": candidate_index[a.candidate.lake_token],
                "aggregate_rank": a.aggregate_rank,
                "aggregate_score": a.aggregate_score,
                "bands": [
                    {
                        "radius_km": b.radius_km,
                        "rank": b.band_rank,
                        "score": b.total_score,
                    }
                    for b in a.band_scores
                ],
            }
            for a in ranked
        ]

    return {
        "source_inventory": selection.source_inventory,
        "scope_counts": selection.scope_counts,
        "atlas_locality_accounting": selection.atlas_locality_accounting,
        "historical_input": evaluate(animal_bundle.localities),
        "all_scopes": evaluate(animal_bundle.fieldwork_localities),
        "domesticated_only": evaluate(selection.domestic),
    }
