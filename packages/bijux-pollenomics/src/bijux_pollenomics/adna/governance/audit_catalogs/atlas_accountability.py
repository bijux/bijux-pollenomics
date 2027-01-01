from __future__ import annotations

from collections import Counter
from pathlib import Path

from ...domain.source_text import source_reference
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
        conflicting_chronology: list[str] = []
        chronology_paths: set[str] = set()
        sample_lineage_paths: set[str] = set()
        source_owner_frequency = Counter(
            owner
            for sample_id in declared_ids
            if isinstance(
                owner := sample_lookup.get(sample_id, {}).get("master_id"), str
            )
            and owner.strip()
        )
        chronology_frequency = Counter(
            support.sample_id for support in row.sample_chronologies
        )
        # Missing or duplicate member owners are reported individually below;
        # only a complete owner roster can identify a foreign chronology support.
        if len(source_owner_frequency) == len(declared_ids) and all(
            count == 1 for count in source_owner_frequency.values()
        ):
            foreign = set(chronology_frequency) - set(source_owner_frequency)
            if foreign:
                names = ", ".join(sorted(str(owner) for owner in foreign))
                raise ValueError(
                    f"Atlas row has a foreign chronology owner: {row.evidence_row_id}: {names}"
                )
        chronology_by_id = {
            support.sample_id: (support.provenance_path, support.provenance_locator)
            for support in row.sample_chronologies
            if chronology_frequency[support.sample_id] == 1
        }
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
            lineage = source_reference(sample, "sample_lineage")
            if lineage is not None:
                sample_lineage_paths.add(lineage[0])
            else:
                missing_lineage.append(sample_id)
            chronology = source_reference(sample, "chronology_provenance")
            owner_id = sample.get("master_id")
            if (
                chronology is None
                or not isinstance(owner_id, str)
                or not owner_id.strip()
            ):
                missing_chronology.append(sample_id)
            elif (
                source_owner_frequency[owner_id] != 1
                or chronology_by_id.get(owner_id) != chronology
            ):
                conflicting_chronology.append(sample_id)
            else:
                chronology_paths.add(chronology[0])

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
            "chronology_evidence_present": owners_present
            and not missing_chronology
            and not conflicting_chronology,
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
            ("conflicting_sample_chronology", conflicting_chronology),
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
