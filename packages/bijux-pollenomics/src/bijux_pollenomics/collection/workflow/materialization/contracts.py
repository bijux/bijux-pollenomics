from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from ....adna.governance.contracts import (
    materialize_adna_governance_contracts,
    write_adna_governance_contract_definitions,
)
from ....core.files import write_json
from ...catalog.spatiotemporal import (
    build_source_spatiotemporal_posture_payload,
)
from ...contracts.families import (
    build_source_family_contract_payload,
    build_source_family_state_matrix_payload,
)
from ...contracts.models import DataCollectionSummary
from ...contracts.repository import (
    build_evidence_artifact_contract_payload,
    build_source_fact_ownership_payload,
)

__all__ = [
    "write_data_contract_surfaces",
    "write_source_family_contract",
    "write_source_family_state_matrix",
    "write_selected_data_contract_surfaces",
]


def write_data_contract_surfaces(summary: DataCollectionSummary) -> None:
    """Write all contract surfaces and validate animal source-library evidence."""
    _write_data_contract_surfaces(summary, materialize_adna_governance_contracts)


def write_selected_data_contract_surfaces(summary: DataCollectionSummary) -> None:
    """Write static contracts without refreshing or validating unselected animal sources."""
    _write_data_contract_surfaces(summary, write_adna_governance_contract_definitions)


def _write_data_contract_surfaces(
    summary: DataCollectionSummary, animal_contract_writer: Callable[[Path], None]
) -> None:
    output_root = summary.output_root
    contract_artifacts = summary.contract_artifacts
    write_source_family_contract(summary)
    write_source_family_state_matrix(summary)
    write_json(
        Path(contract_artifacts["source_spatiotemporal_posture_registry"]),
        build_source_spatiotemporal_posture_payload(output_root),
    )
    write_json(
        Path(contract_artifacts["source_fact_ownership_registry"]),
        build_source_fact_ownership_payload(),
    )
    write_json(
        Path(contract_artifacts["evidence_artifact_contracts"]),
        build_evidence_artifact_contract_payload(),
    )
    animal_contract_writer(output_root)


def write_source_family_state_matrix(summary: DataCollectionSummary) -> None:
    """Write the source-family state matrix from one collection summary."""
    write_json(
        Path(summary.contract_artifacts["source_family_evidence_stage_matrix"]),
        build_source_family_state_matrix_payload(
            summary.output_root,
            version=summary.version,
            counts={
                "aadr_file_count": summary.aadr_file_count,
                "landclim_site_count": summary.landclim_site_count,
                "landclim_grid_cell_count": summary.landclim_grid_cell_count,
                "landclim_temporal_grid_feature_count": (
                    summary.landclim_temporal_grid_feature_count
                ),
                "neotoma_point_count": summary.neotoma_point_count,
                "sead_point_count": summary.sead_point_count,
                "raa_total_site_count": summary.raa_total_site_count,
                "raa_heritage_site_count": summary.raa_heritage_site_count,
                "svar_lake_count": summary.svar_lake_count,
            },
        ),
    )


def write_source_family_contract(summary: DataCollectionSummary) -> None:
    """Write the source-family contract declared by the collection summary."""
    write_json(
        Path(summary.contract_artifacts["source_family_contracts"]),
        build_source_family_contract_payload(summary.version),
    )
