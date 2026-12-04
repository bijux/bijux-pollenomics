"""Capture-bound observations of atlas locality admission decisions."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import json
from types import MappingProxyType
from typing import Literal, cast, get_args

from .models import AnimalAtlasEvidenceRow

AtlasLocalityStage = Literal[
    "project_unavailable",
    "locality_identity_unavailable",
    "coordinate_provenance_unavailable",
    "coordinate_not_mappable",
    "coordinates_unavailable",
    "sample_ownership_unavailable",
    "animal_scope_unavailable",
    "sample_chronology_unsupported",
    "site_evidence_unavailable",
    "admitted",
]
ATLAS_LOCALITY_STAGES = frozenset(get_args(AtlasLocalityStage))


@dataclass(frozen=True)
class AtlasLocalityDecision:
    """First decision for one locality occurrence in a selected species file."""

    species_slug: str
    occurrence_index: int
    stage: str
    evidence_row_id: str | None = None


@dataclass(frozen=True)
class CapturedAtlasLocalityAccounting:
    """Selected input outcomes, not source authentication or global coverage."""

    rows: tuple[AnimalAtlasEvidenceRow, ...]
    decisions: tuple[AtlasLocalityDecision, ...]
    locality_sources: Mapping[str, str]
    _input_identity_json: str

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "locality_sources", MappingProxyType(dict(self.locality_sources))
        )

    @classmethod
    def from_snapshot(
        cls,
        rows: tuple[AnimalAtlasEvidenceRow, ...],
        decisions: tuple[AtlasLocalityDecision, ...],
        locality_sources: Mapping[str, str],
        input_identity: dict[str, object],
    ) -> CapturedAtlasLocalityAccounting:
        """Copy the selected input summary into this in-memory snapshot."""
        return cls(
            rows,
            decisions,
            locality_sources,
            json.dumps(input_identity, sort_keys=True),
        )

    @property
    def input_identity(self) -> dict[str, object]:
        """Return a fresh copy of the selected input identity summary."""
        return cast(dict[str, object], json.loads(self._input_identity_json))
