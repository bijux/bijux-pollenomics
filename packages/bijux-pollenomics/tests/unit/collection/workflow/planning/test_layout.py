from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from bijux_pollenomics.adna.species.tracked_data import (
    materialize_tracked_species_root,
)
from bijux_pollenomics.collection.workflow.planning.layout import (
    AVAILABLE_SOURCES,
    DATA_LAYOUT_INDEX,
    DATA_SOURCE_INDEX,
    build_source_output_roots,
    ensure_curated_species_adna_layout,
    ensure_homo_sapiens_adna_layout,
    render_data_root_readme_for,
    render_homo_sapiens_readme,
    write_data_directory_readme,
)


class DataLayoutUnitTests(unittest.TestCase):
    def test_build_source_output_roots_covers_all_tracked_sources(self) -> None:
        roots = build_source_output_roots(Path("/tmp/custom-data"), "v62.0")

        self.assertEqual(roots["aadr"], "/tmp/custom-data/aadr")
        self.assertEqual(roots["aadr_version_dir"], "/tmp/custom-data/aadr/v62.0")
        self.assertEqual(
            {key for key in roots if key not in {"aadr", "aadr_version_dir"}},
            set(AVAILABLE_SOURCES) - {"aadr"},
        )

    def test_render_data_root_readme_for_uses_requested_root_name(self) -> None:
        readme = render_data_root_readme_for(Path("/tmp/custom-data"), "v99.1")

        self.assertIn("governing evidence state for Pollenomics", readme)
        self.assertIn("governed species-owned ancient-DNA views", readme)
        self.assertIn("`custom-data/`", readme)
        self.assertIn("│   ├── equus_caballus", readme)
        self.assertIn("│   ├── bos_taurus", readme)
        self.assertIn("│   ├── canis_lupus_familiaris", readme)
        self.assertIn("│   ├── camelus_dromedarius", readme)
        self.assertIn("│   ├── rangifer_tarandus", readme)
        self.assertIn("│   ├── felis_catus", readme)
        self.assertIn("│   ├── equus_asinus", readme)
        self.assertIn("│   └── homo_sapiens", readme)
        self.assertIn("│   ├── governance", readme)
        self.assertIn("│   │   └── source_library", readme)
        self.assertIn("│   └── final", readme)
        self.assertIn("│   │       │   └── aadr -> ../../../../aadr", readme)
        self.assertIn(
            "│   │           └── aadr_v99.1_source_accountability.json", readme
        )
        self.assertIn("│   └── v99.1", readme)
        self.assertIn("collection_summary.json", readme)
        self.assertIn("source_family_contracts.json", readme)
        self.assertIn("source_family_evidence_stage_matrix.json", readme)
        self.assertIn("source_fact_ownership_registry.json", readme)
        self.assertIn("evidence_artifact_contracts.json", readme)
        self.assertIn("`Homo sapiens` ancient DNA is governed under", readme)
        self.assertIn("`adna/species/equus_caballus/`", readme)
        self.assertIn("`adna/species/bos_taurus/`", readme)
        self.assertIn("`adna/species/canis_lupus_familiaris/`", readme)
        self.assertIn("`adna/species/camelus_dromedarius/`", readme)
        self.assertIn("`adna/species/rangifer_tarandus/`", readme)
        self.assertIn("`adna/governance/source_library/project_registry.json`", readme)
        self.assertIn("`adna/governance/surface_role_registry.json`", readme)
        self.assertIn(
            "`adna/governance/source_library/project_surface_contract.json`", readme
        )
        self.assertIn("`adna/final/`", readme)
        self.assertIn("## Audit One Data Claim", readme)
        self.assertIn("## Refresh Safety", readme)
        self.assertIn("species-evidence-views.md", readme)
        self.assertIn("```mermaid", readme)
        self.assertIn(
            f"[`docs/public/pollenomics-data/sources/index.md`]({DATA_SOURCE_INDEX})",
            readme,
        )
        self.assertIn(
            "[`docs/public/pollenomics-data/overview/data-directory-layout.md`]"
            f"({DATA_LAYOUT_INDEX})",
            readme,
        )

    def test_write_data_directory_readme_writes_readme_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "custom-data"
            output_root.mkdir(parents=True, exist_ok=True)

            write_data_directory_readme(output_root, "v62.0")

            self.assertTrue((output_root / "README.md").exists())

    def test_ensure_homo_sapiens_adna_layout_creates_species_view(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"
            output_root.mkdir(parents=True, exist_ok=True)

            ensure_homo_sapiens_adna_layout(output_root)

            species_root = output_root / "adna" / "species" / "homo_sapiens"
            self.assertTrue((species_root / "normalized").is_dir())
            self.assertTrue((species_root / "manifests").is_dir())
            self.assertTrue((species_root / "reports").is_dir())
            self.assertTrue((species_root / "review").is_dir())
            raw_aadr = species_root / "raw" / "aadr"
            self.assertTrue(raw_aadr.is_symlink())
            self.assertEqual(raw_aadr.readlink().as_posix(), "../../../../aadr")
            readme = (species_root / "README.md").read_text(encoding="utf-8")
            self.assertEqual(
                readme, render_homo_sapiens_readme(output_root=output_root)
            )
            self.assertIn("## Current Material State", readme)
            self.assertIn("## Evidence Boundary", readme)
            self.assertIn("compact source-accountability", readme)
            self.assertIn(
                "does not close those downstream scientific boundaries", readme
            )

    def test_homo_sapiens_layout_uses_requested_aadr_release(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"
            output_root.mkdir(parents=True, exist_ok=True)

            ensure_homo_sapiens_adna_layout(output_root, version="v99.1")

            readme = (
                output_root / "adna" / "species" / "homo_sapiens" / "README.md"
            ).read_text(encoding="utf-8")
            self.assertEqual(
                readme, render_homo_sapiens_readme("v99.1", output_root=output_root)
            )
            self.assertIn("raw/aadr/v99.1/release_manifest.json", readme)
            self.assertIn("review/aadr_v99.1_source_accountability.json", readme)
            self.assertNotIn("v66", readme)

    def test_ensure_curated_species_adna_layout_creates_nonhuman_species_roots(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"
            output_root.mkdir(parents=True, exist_ok=True)

            ensure_curated_species_adna_layout(output_root)

            horse_root = output_root / "adna" / "species" / "equus_caballus"
            dog_root = output_root / "adna" / "species" / "canis_lupus_familiaris"
            camel_root = output_root / "adna" / "species" / "camelus_dromedarius"
            donkey_root = output_root / "adna" / "species" / "equus_asinus"

            for root in (horse_root, dog_root, camel_root, donkey_root):
                self.assertTrue((root / "raw").is_dir())
                self.assertTrue((root / "normalized").is_dir())
                self.assertTrue((root / "manifests").is_dir())
                self.assertTrue((root / "reports").is_dir())
                self.assertTrue((root / "review").is_dir())
            self.assertTrue((output_root / "adna" / "governance").is_dir())
            self.assertTrue(
                (output_root / "adna" / "governance" / "source_library").is_dir()
            )
            self.assertTrue((output_root / "adna" / "final").is_dir())

    def test_materialize_tracked_species_root_writes_real_reviewable_files(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"
            output_root.mkdir(parents=True, exist_ok=True)

            materialize_tracked_species_root(output_root, "horse")

            horse_root = output_root / "adna" / "species" / "equus_caballus"
            self.assertTrue((horse_root / "README.md").is_file())
            horse_readme = (horse_root / "README.md").read_text(encoding="utf-8")
            self.assertIn("# Horse Evidence View", horse_readme)
            self.assertIn("## Current Curation Snapshot", horse_readme)
            self.assertIn("## Inspect The Evidence", horse_readme)
            self.assertIn("## Evidence Boundary", horse_readme)
            self.assertTrue((horse_root / "raw" / "archive_inventory.json").is_file())
            self.assertTrue((horse_root / "raw" / "archive_inventory.csv").is_file())
            self.assertTrue((horse_root / "raw" / "source_snapshot.json").is_file())
            self.assertTrue((horse_root / "raw" / "source_snapshot.csv").is_file())
            self.assertTrue(
                (horse_root / "normalized" / "sample_records.csv").is_file()
            )
            self.assertTrue(
                (horse_root / "normalized" / "sample_records.json").is_file()
            )
            self.assertTrue(
                (horse_root / "normalized" / "coordinate_provenance.csv").is_file()
            )
            self.assertTrue(
                (horse_root / "normalized" / "coordinate_provenance.json").is_file()
            )
            self.assertTrue((horse_root / "normalized" / "site_evidence.csv").is_file())
            self.assertTrue(
                (horse_root / "normalized" / "site_evidence.json").is_file()
            )
            self.assertTrue(
                (horse_root / "normalized" / "project_summaries.csv").is_file()
            )
            self.assertTrue(
                (horse_root / "normalized" / "project_summaries.json").is_file()
            )
            self.assertTrue(
                (horse_root / "normalized" / "locality_summaries.csv").is_file()
            )
            self.assertTrue(
                (horse_root / "normalized" / "locality_summaries.json").is_file()
            )
            self.assertTrue(
                (horse_root / "manifests" / "species_manifest.json").is_file()
            )
            self.assertTrue(
                (horse_root / "manifests" / "curation_manifest.json").is_file()
            )
            self.assertTrue(
                (horse_root / "manifests" / "project_manifest.json").is_file()
            )
            self.assertTrue(
                (horse_root / "manifests" / "runtime_manifest.json").is_file()
            )
            self.assertTrue(
                (horse_root / "manifests" / "normalization_bundle.json").is_file()
            )
            self.assertTrue(
                (horse_root / "manifests" / "citation_manifest.csv").is_file()
            )
            self.assertTrue((horse_root / "reports" / "support_summary.json").is_file())
            self.assertTrue((horse_root / "reports" / "support_summary.md").is_file())
            self.assertTrue(
                (horse_root / "reports" / "project_recovery_deficits.json").is_file()
            )
            self.assertTrue(
                (horse_root / "reports" / "project_recovery_deficits.md").is_file()
            )
            self.assertTrue((horse_root / "review" / "species_review.json").is_file())
            self.assertTrue(
                (horse_root / "review" / "archive_integrity.json").is_file()
            )
            self.assertTrue((horse_root / "review" / "species_review.md").is_file())
