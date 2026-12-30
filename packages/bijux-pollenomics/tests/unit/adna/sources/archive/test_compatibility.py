from __future__ import annotations

import hashlib
import json
import unittest

from bijux_pollenomics.adna.sources import archive
from bijux_pollenomics.adna.sources import ena as legacy_archive
from bijux_pollenomics.adna.sources.archive import ena


class ArchiveCompatibilityTests(unittest.TestCase):
    def test_legacy_surface_reexports_canonical_archive_objects(self) -> None:
        self.assertIs(legacy_archive.AdnaArchiveProject, archive.AdnaArchiveProject)
        self.assertIs(legacy_archive.AdnaPaperLinkage, archive.AdnaPaperLinkage)
        self.assertIs(legacy_archive.AdnaEnaQuery, ena.AdnaEnaQuery)
        self.assertIs(legacy_archive.AdnaEnaRecord, ena.AdnaEnaRecord)
        self.assertIs(
            legacy_archive.build_archive_project_catalog,
            archive.build_archive_project_catalog,
        )
        self.assertIs(
            legacy_archive.build_ena_filereport_url,
            ena.build_ena_filereport_url,
        )

    def test_legacy_surface_and_catalog_bytes_are_pinned(self) -> None:
        self.assertEqual(
            legacy_archive.__all__,
            [
                "ADNA_ACCESSION_SCOPES",
                "ADNA_ACCESS_POLICIES",
                "ADNA_DOMESTICATION_SCOPES",
                "ADNA_ENA_RESULT_KINDS",
                "ADNA_PROJECT_EVIDENCE_STRENGTHS",
                "AdnaArchiveProject",
                "AdnaEnaQuery",
                "AdnaEnaRecord",
                "AdnaPaperLinkage",
                "build_archive_project_catalog",
                "build_ena_filereport_url",
                "build_species_archive_projects",
                "classify_archive_project_evidence",
                "parse_ena_filereport_tsv",
            ],
        )
        payload = [row.as_dict() for row in archive.build_archive_project_catalog()]
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()

        self.assertEqual(len(canonical), 47_096)
        self.assertEqual(
            hashlib.sha256(canonical).hexdigest(),
            "a0c385c2d558a533db1e8d2cfb77aab562718ce3747d1818319297d45c3fed03",
        )

    def test_analysis_profile_preserves_other_catalog_metadata(self) -> None:
        payload = [row.as_dict() for row in archive.build_archive_project_catalog()]
        projects = [row for row in payload if row["project_accession"] == "PRJEB55549"]
        self.assertEqual(len(projects), 1)
        project = projects[0]
        url = project["metadata_url"]
        assert isinstance(url, str)
        self.assertEqual(url.count("submitted_ftp,submitted_format"), 1)
        project["metadata_url"] = url.replace(
            "submitted_ftp,submitted_format", "submitted_ftp,bam_ftp"
        )
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(len(canonical), 47_087)
        self.assertEqual(
            hashlib.sha256(canonical).hexdigest(),
            "4085dda5fe04c997fe439b47a2468ae7e1c0cd8d0a275283e501f3286a4fbe32",
        )


if __name__ == "__main__":
    unittest.main()
