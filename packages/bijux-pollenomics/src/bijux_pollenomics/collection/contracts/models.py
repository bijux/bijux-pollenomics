"""Typed records for source acquisition, traceability, and collection outputs."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

from .cardinality import require_nonnegative_count
from .families import SourceFamilyStateRow
from .occurrence_chronology import ContextOccurrenceSupport

SOURCE_INVENTORY_ENCODING = "source-inventory-json.v2"
LEGACY_SOURCE_INVENTORY_ENCODING = "source-inventory-nul.v1"


@dataclass(frozen=True)
class SourceAcquisitionMetadata:
    """Machine-readable provenance for one upstream source refresh."""

    source: str
    version: str
    license: str
    retrieved_on: str
    acquisition_method: str


@dataclass(frozen=True)
class SourceProvenanceRecord:
    """Resolved provenance ledger for a normalized source tree."""

    source: str
    display_name: str
    evidence_family: str
    version: str
    license: str
    retrieved_on: str
    acquisition_method: str
    snapshot_root: str
    normalized_root: str
    snapshot_sha256: str
    normalized_sha256: str
    inventory_encoding: str = LEGACY_SOURCE_INVENTORY_ENCODING


@dataclass(frozen=True)
class SourceReplacementRule:
    """Refresh policy for replacing staged or final source outputs.

    Runtime-owned callback candidates have no planning-time staging path. A null
    path identifies that policy; historical fixed-stage rules retain their text.
    """

    source: str
    refresh_mode: str
    final_output_root: str
    staging_output_root: str | None
    destructive_refresh: bool
    preserves_previous_on_failure: bool


@dataclass(frozen=True)
class SourceTraceabilityRecord:
    """Hash-based traceability record for one upstream source version."""

    source: str
    source_identity: str
    source_version: str
    snapshot_sha256: str
    normalized_sha256: str
    dispute_token: str
    inventory_encoding: str = LEGACY_SOURCE_INVENTORY_ENCODING


@dataclass(frozen=True)
class ContextPointRecord:
    """Point-layer capture with record-owned copies of nested evidence.

    Construction and dataclass replacement snapshot caller mappings and source
    components. Frozen attributes do not make those owned mappings immutable;
    editing one record must not edit its input, sibling or returned projection.
    Inputs must remain stable during construction; this is not an atomic
    snapshot of concurrently mutated objects.
    This ownership contract does not validate the underlying source claims.
    """

    source: str
    layer_key: str
    layer_label: str
    category: str
    country: str
    record_id: str
    name: str
    latitude: float
    longitude: float
    geometry_type: str
    subtitle: str
    description: str
    source_url: str
    record_count: int
    popup_rows: tuple[tuple[str, str], ...]
    time_start_bp: int | None = None
    time_end_bp: int | None = None
    time_mean_bp: int | None = None
    time_label: str = ""
    temporal_semantics: dict[str, object] | None = None
    site_uuid: str | None = None
    occurrence_supports: tuple[ContextOccurrenceSupport, ...] | None = None
    source_record: dict[str, object] | None = None

    def __post_init__(self) -> None:
        """Reject malformed cardinalities at the shared context-record boundary."""
        require_nonnegative_count(
            self.record_count,
            field="context point record_count",
        )
        if self.occurrence_supports is not None and (
            not isinstance(self.occurrence_supports, tuple)
            or any(
                not isinstance(support, ContextOccurrenceSupport)
                for support in self.occurrence_supports
            )
        ):
            raise ValueError(
                "Context occurrence_supports must contain typed source components"
            )
        identifiers = [
            support.support_id for support in (self.occurrence_supports or ())
        ]
        if len(set(identifiers)) != len(identifiers):
            raise ValueError(
                "Context occurrence_supports contains duplicate source identifiers"
            )
        for name in ("temporal_semantics", "source_record"):
            value = getattr(self, name)
            if value is None:
                continue
            if not isinstance(value, dict):
                raise ValueError(f"Context {name} must preserve an object or absence")
            object.__setattr__(self, name, deepcopy(value))
        if self.occurrence_supports is not None:
            object.__setattr__(
                self, "occurrence_supports", deepcopy(self.occurrence_supports)
            )


@dataclass(frozen=True)
class ContextDataReport:
    """Summary of context collection counts staged for one run."""

    generated_on: str
    output_root: Path
    landclim_site_count: int
    landclim_grid_cell_count: int
    landclim_temporal_grid_feature_count: int
    neotoma_point_count: int
    sead_point_count: int
    raa_total_site_count: int
    raa_heritage_site_count: int
    svar_lake_count: int


@dataclass(frozen=True)
class DataCollectionSummary:
    """Compact machine-readable summary of a source collection run."""

    generated_on: str
    output_root: Path
    version: str
    collected_sources: tuple[str, ...]
    source_output_roots: dict[str, str]
    source_metadata: dict[str, SourceAcquisitionMetadata]
    source_hashes: dict[str, dict[str, str]]
    source_provenance: dict[str, SourceProvenanceRecord]
    source_replacement_rules: dict[str, SourceReplacementRule]
    source_traceability: dict[str, SourceTraceabilityRecord]
    contract_artifacts: dict[str, str]
    source_family_state_rows: tuple[SourceFamilyStateRow, ...]
    boundary_source: str | None
    aadr_file_count: int
    landclim_site_count: int
    landclim_grid_cell_count: int
    landclim_temporal_grid_feature_count: int
    neotoma_point_count: int
    sead_point_count: int
    raa_total_site_count: int
    raa_heritage_site_count: int
    svar_lake_count: int
    summary_path: Path


@dataclass(frozen=True)
class DataCollectionReport:
    """Full report describing a staged context-data collection run."""

    generated_on: str
    output_root: Path
    version: str
    collected_sources: tuple[str, ...]
    source_output_roots: dict[str, str]
    source_metadata: dict[str, SourceAcquisitionMetadata]
    source_hashes: dict[str, dict[str, str]]
    source_provenance: dict[str, SourceProvenanceRecord]
    source_replacement_rules: dict[str, SourceReplacementRule]
    source_traceability: dict[str, SourceTraceabilityRecord]
    contract_artifacts: dict[str, str]
    source_family_state_rows: tuple[SourceFamilyStateRow, ...]
    aadr_file_count: int
    landclim_site_count: int
    landclim_grid_cell_count: int
    landclim_temporal_grid_feature_count: int
    neotoma_point_count: int
    sead_point_count: int
    raa_total_site_count: int
    raa_heritage_site_count: int
    svar_lake_count: int
    boundary_source: str | None
    summary_path: Path
