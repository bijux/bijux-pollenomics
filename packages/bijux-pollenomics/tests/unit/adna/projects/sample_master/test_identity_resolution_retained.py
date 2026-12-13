"""Replay duplicate ambiguity against retained source-owned sample rows."""

from hashlib import sha256
import os
from pathlib import Path

from bijux_pollenomics.adna.projects.evidence import coordinates, sites
from bijux_pollenomics.adna.projects.registry import localities as registry_localities
from bijux_pollenomics.adna.projects.registry import samples as registry_samples
from bijux_pollenomics.adna.projects.sample_master import service as master
from bijux_pollenomics.adna.workflow.normalization import (
    build_species_normalization_bundle,
)
from bijux_pollenomics.adna.workflow.normalization import (
    localities as locality_normalization,
)
from bijux_pollenomics.adna.workflow.normalization import (
    samples as sample_normalization,
)
from bijux_pollenomics.core.repository import repository_data_root


def test_retained_ambiguous_rows_do_not_gain_normalized_admission(monkeypatch):
    selected = os.environ.get("BIJUX_ANIMAL_IDENTITY_DATA_ROOT")
    data = Path(selected) if selected else repository_data_root(__file__)
    if not data.is_absolute():
        raise ValueError("Animal identity data root must be absolute")
    pins = {
        "adna/governance/source_library/projects/PRJEB90141/native_sample_context.json": "05e596fda368e6eee16d6f1b68ec249324b697341ee1645fe7f1f9193c5098a7",
        "adna/governance/source_library/papers/10.1093-gbe-evaf181/supplementary/GBE_Supplementary_Tables_S1-18_Goat_imputation.xlsx": "da5eeb7f8f63110b572621df8d66fa06ffbaa2291df018a01656c93350f5010f",
        "adna/governance/source_library/projects/PRJEB90141/archive_metadata.html.gz": "16aa1d4d4b3a483d2497bb4e57d1a8f917418ca7c2091eb4aa11da7c34b81b6e",
        "adna/governance/source_library/projects/SRP073444/archive_metadata.html.gz": "a173a52daf955ef12fa99963b87ef4fd5bd0afaf86f5cd39735e90f2db2eefcc",
        "adna/governance/source_library/projects/SRP073444/ena_run_samples.tsv": "fda2ea49e06d0380110fc846cd99ae6274259dfb91c7e8a414e1157e6542d384",
        "adna/governance/source_library/projects/SRP073444/paper_table_s1_sample_bridge.csv": "c9f884a97e306f5be43af187b06a00cbf5a4d0a789d2bcd4f23d169fa9202d14",
    }
    for path, expected in pins.items():
        assert sha256((data / path).read_bytes()).hexdigest() == expected
    for module in (
        registry_samples,
        registry_localities,
        coordinates,
        sites,
        sample_normalization,
        locality_normalization,
    ):
        monkeypatch.setattr(module, "_default_data_root", lambda: data)
    original_adapter = master._project_specific_sample_rows
    for species, project_id, sample_id, expected_count in (
        ("goat", "PRJEB90141", "prjeb90141:samea4453841", 0),
        ("camel", "SRP073444", "srp073444:samn04631877", 18),
    ):
        before = build_species_normalization_bundle(species)
        original = next(
            row
            for row in master.build_project_sample_master_rows(data, project_id)
            if row.repo_stable_sample_id == sample_id
        )
        assert original.sample_identity_resolution == "ambiguous"
        assert original.sample_ambiguity_note

        def repeat(output_root, species_definition, project):
            rows = original_adapter(output_root, species_definition, project)
            if project.project_accession != project_id:
                return rows
            target = next(row for row in rows if row.repo_stable_sample_id == sample_id)
            return (*rows, target)

        with monkeypatch.context() as duplicate:
            duplicate.setattr(master, "_project_specific_sample_rows", repeat)
            merged = next(
                row
                for row in master.build_project_sample_master_rows(data, project_id)
                if row.repo_stable_sample_id == sample_id
            )
            after = build_species_normalization_bundle(species)
        before_ids = sorted(
            row.master_id
            for row in before.sample_records
            if row.project_accession == project_id
        )
        after_ids = sorted(
            row.master_id
            for row in after.sample_records
            if row.project_accession == project_id
        )
        assert merged.sample_identity_resolution == "ambiguous"
        assert merged.sample_ambiguity_note == original.sample_ambiguity_note
        assert before_ids == after_ids
        assert len(before_ids) == expected_count
        assert sample_id not in after_ids
    for path, expected in pins.items():
        assert sha256((data / path).read_bytes()).hexdigest() == expected
