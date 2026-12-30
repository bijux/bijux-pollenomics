from __future__ import annotations

from pathlib import Path

from .contracts import AtlasAccountability, AtlasAccountabilityRow, AtlasMemberRefusal
from .repository import _load_all_sample_rows_by_id, _nested_string


def build_animal_atlas_candidate_accountability(data_root: Path) -> AtlasAccountability:
    """Require every checked-in final atlas candidate row to keep full evidence anchors."""
    from bijux_pollenomics.adna.governance.atlas_candidates import (
        build_tracked_animal_atlas_evidence_rows,
    )

    sample_lookup = _load_all_sample_rows_by_id(Path(data_root))
    rows: list[AtlasAccountabilityRow] = []
    refusals: list[AtlasMemberRefusal] = []
    passed_row_count = 0
    for row in build_tracked_animal_atlas_evidence_rows(Path(data_root)):
        declared_ids = row.sample_record_ids
        if not declared_ids or len(set(declared_ids)) != len(declared_ids):
            raise ValueError(
                f"Atlas row requires distinct canonical members: {row.evidence_row_id}"
            )
        missing_samples: list[str] = []
        wrong_owners: list[str] = []
        missing_lineage: list[str] = []
        missing_chronology: list[str] = []
        chronology_paths: set[str] = set()
        sample_lineage_paths: set[str] = set()
        for sample_id in declared_ids:
            sample = sample_lookup.get(sample_id)
            if sample is None:
                missing_samples.append(sample_id)
                continue
            if (
                sample.get("species_latin_name") != row.species_latin_name
                or sample.get("project_accession") not in row.project_accessions
                or _nested_string(sample, "locality_identity", "stable_token")
                != row.site_record_id
            ):
                wrong_owners.append(sample_id)
                continue
            lineage = _qualified_path(sample, "sample_lineage")
            if lineage:
                sample_lineage_paths.add(lineage)
            else:
                missing_lineage.append(sample_id)
            chronology = _qualified_path(sample, "chronology_provenance")
            if chronology:
                chronology_paths.add(chronology)
            else:
                missing_chronology.append(sample_id)

        owners_present = not missing_samples and not wrong_owners
        row_payload: AtlasAccountabilityRow = {
            "evidence_row_id": row.evidence_row_id,
            "species_latin_name": row.species_latin_name,
            "project_accession": row.primary_project_accession,
            "site_record_id": row.site_record_id,
            "sample_record_ids": list(row.sample_record_ids),
            "sample_rows_present": not missing_samples,
            "sample_lineage_present": owners_present and not missing_lineage,
            "site_evidence_present": bool(
                row.source_artifact_path.strip() and row.source_locator.strip()
            ),
            "chronology_evidence_present": owners_present and not missing_chronology,
            "coordinate_provenance_present": bool(
                row.coordinate_source_artifact_path.strip()
                and row.coordinate_source_locator.strip()
            ),
            "sample_locality_matches_site_record": owners_present,
            "sample_lineage_paths": sorted(sample_lineage_paths),
            "site_evidence_path": row.source_artifact_path,
            "site_evidence_locator": row.source_locator,
            "chronology_provenance_paths": sorted(chronology_paths),
            "coordinate_provenance_path": row.coordinate_source_artifact_path,
            "coordinate_provenance_locator": row.coordinate_source_locator,
            "fully_accountable": False,
        }
        row_payload["fully_accountable"] = all(
            (
                row_payload["sample_rows_present"],
                row_payload["sample_lineage_present"],
                row_payload["site_evidence_present"],
                row_payload["chronology_evidence_present"],
                row_payload["coordinate_provenance_present"],
                row_payload["sample_locality_matches_site_record"],
            )
        )
        for reason, ids in (
            ("missing_sample", missing_samples),
            ("conflicting_sample_owner", wrong_owners),
            ("missing_sample_lineage", missing_lineage),
            ("missing_sample_chronology", missing_chronology),
        ):
            refusals.extend(
                {
                    "evidence_row_id": row.evidence_row_id,
                    "sample_record_id": sample_id,
                    "reason": reason,
                }
                for sample_id in sorted(ids)
            )
        if row_payload["fully_accountable"]:
            passed_row_count += 1
        rows.append(row_payload)
    return {
        "schema_version": "animal-atlas-candidate-accountability.v2",
        "candidate_row_count": len(rows),
        "passed_row_count": passed_row_count,
        "overall_ok": passed_row_count == len(rows),
        "member_refusals": refusals,
        "rows": rows,
    }


def _qualified_path(sample: dict[str, object], prefix: str) -> str:
    path = sample.get(f"{prefix}_path")
    locator = sample.get(f"{prefix}_locator")
    if isinstance(path, str) and isinstance(locator, str) and locator.strip():
        return path.strip()
    return ""
