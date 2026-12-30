from __future__ import annotations

import unittest

from bijux_pollenomics.adna import (
    ADNA_COORDINATE_PROVENANCE_CLASSES,
    ADNA_MAPPING_POSTURES,
)
from bijux_pollenomics.adna.projects.evidence.coordinates import (
    build_species_coordinate_provenance_rows,
    resolve_project_coordinate_provenance,
)
from bijux_pollenomics.adna.projects.evidence.sites import (
    resolve_project_site_evidence,
)


class AdnaCoordinateProvenanceUnitTests(unittest.TestCase):
    def test_resolve_project_coordinate_provenance_returns_point_ready_horse_anchor(
        self,
    ) -> None:
        rows = resolve_project_coordinate_provenance("PRJEB22390")

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row.coordinate_basis, "named_site_geocoding")
        self.assertEqual(row.mapping_posture, "mappable_point")
        self.assertEqual(row.coordinate_confidence, "approximate")
        self.assertIn("Botai", row.resolved_place_text)
        self.assertEqual(row.latitude_text, "52.99")
        self.assertEqual(row.longitude_text, "69.15")

    def test_resolve_project_coordinate_provenance_maps_two_site_anchored_pig_samples(
        self,
    ) -> None:
        rows = resolve_project_coordinate_provenance("PRJEB30282")

        self.assertEqual(len(rows), 2)
        self.assertEqual({row.site_label for row in rows}, {"Bundsø", "Trelleborg"})
        self.assertTrue(
            all(row.coordinate_basis == "named_site_geocoding" for row in rows)
        )
        self.assertTrue(all(row.mapping_posture == "mappable_point" for row in rows))
        self.assertTrue(all(row.coordinate_confidence == "approximate" for row in rows))

    def test_resolve_project_coordinate_provenance_keeps_named_place_geocoding_details(
        self,
    ) -> None:
        rows = resolve_project_coordinate_provenance("SRP073444")

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row.site_label, "Site 1040 near Wadi Halfa C. thomasi context")
        self.assertEqual(row.species_latin_name, "Camelus dromedarius")
        self.assertIn("C. thomasi", row.interpretation_note)
        self.assertEqual(row.original_place_text, "Site 1040 near Wadi Halfa")
        self.assertEqual(row.resolved_place_text, "Wadi Halfa")
        self.assertEqual(row.geocoding_method, "manual_named_place_resolution")
        self.assertIn("Wadi Halfa", row.geocoder_or_gazetteer)
        self.assertEqual(row.chronology_text, "Late Pleistocene")
        self.assertIsNone(row.time_start_bp)
        self.assertIsNone(row.time_end_bp)

    def test_region_context_provenance_does_not_invent_sample_time(self) -> None:
        for accession in ("PRJNA705960", "SRS1407451", "PRJEB60484"):
            row = resolve_project_coordinate_provenance(accession)[0]
            self.assertNotEqual(row.mapping_posture, "mappable_point")
            self.assertIsNone(row.time_start_bp)
            self.assertIsNone(row.time_end_bp)

    def test_resolve_project_coordinate_provenance_prefers_direct_horse_coordinates(
        self,
    ) -> None:
        rows = resolve_project_coordinate_provenance("PRJEB44430")

        ginnerup = next(row for row in rows if row.site_label == "Ginnerup")
        self.assertEqual(ginnerup.coordinate_basis, "supplementary_table_coordinates")
        self.assertEqual(ginnerup.mapping_posture, "mappable_point")
        self.assertEqual(ginnerup.coordinate_confidence, "exact")
        self.assertEqual(ginnerup.latitude_text, "56.41134")
        self.assertEqual(ginnerup.longitude_text, "10.74481")
        self.assertEqual(ginnerup.paper_doi, "10.1038/s41586-021-04018-9")

    def test_build_species_coordinate_provenance_rows_preserves_requested_accession_order(
        self,
    ) -> None:
        rows = build_species_coordinate_provenance_rows(
            ("PRJEB59481", "PRJEB22390", "unknown")
        )

        self.assertEqual(
            [row.project_accession for row in rows],
            ["PRJEB59481", "PRJEB59481", "PRJEB22390"],
        )

    def test_baltic_sheep_sites_use_official_ena_coordinates(self) -> None:
        rows = resolve_project_coordinate_provenance("PRJEB59481")

        self.assertEqual(
            {row.site_label for row in rows}, {"Kastelholm", "Stora Förvar"}
        )
        self.assertTrue(all(row.mapping_posture == "mappable_point" for row in rows))
        self.assertTrue(
            all(row.coordinate_basis == "archive_coordinates" for row in rows)
        )
        self.assertTrue(
            all(
                row.coordinate_confidence == "source_reported_two_decimal_degrees"
                for row in rows
            )
        )
        self.assertTrue(all(row.latitude_text and row.longitude_text for row in rows))
        self.assertEqual(
            {(row.latitude_text, row.longitude_text) for row in rows},
            {("60.23", "20.08"), ("57.29", "17.97")},
        )
        self.assertTrue(all(row.time_start_bp is None for row in rows))
        self.assertTrue(all(row.time_end_bp is None for row in rows))

    def test_cat_coordinate_provenance_only_publishes_admitted_sample_pairs(
        self,
    ) -> None:
        rows = resolve_project_coordinate_provenance("PRJEB81815")

        self.assertEqual(len(rows), 40)
        self.assertTrue(all(row.mapping_posture == "mappable_point" for row in rows))
        self.assertTrue(
            all(
                row.coordinate_basis == "supplementary_table_coordinates"
                for row in rows
            )
        )
        self.assertTrue(
            all(
                row.domestication_context == "mixed_source_native_cat_taxa"
                for row in rows
            )
        )
        self.assertTrue(all(row.latitude_text and row.longitude_text for row in rows))
        self.assertTrue(
            all("transect" not in row.site_label.casefold() for row in rows)
        )

    def test_coordinate_provenance_constants_expose_supported_classes(self) -> None:
        self.assertIn("named_site_geocoding", ADNA_COORDINATE_PROVENANCE_CLASSES)
        self.assertIn("region_centroid_fallback", ADNA_COORDINATE_PROVENANCE_CLASSES)
        self.assertIn("mappable_point", ADNA_MAPPING_POSTURES)
        self.assertIn("refused_region_only", ADNA_MAPPING_POSTURES)

    def test_aurochs_coordinates_remain_wild_or_progenitor_context(self) -> None:
        rows = resolve_project_coordinate_provenance("PRJEB75467")

        self.assertEqual(len(rows), 24)
        self.assertTrue(all(row.mapping_posture == "mappable_point" for row in rows))
        self.assertTrue(
            all(
                row.domestication_context == "wild_or_progenitor_context"
                and not row.comparator_context
                for row in rows
            )
        )
        self.assertTrue(all(row.coordinate_confidence == "approximate" for row in rows))
        self.assertTrue(
            all(
                row.coordinate_basis == "supplementary_proximal_site_coordinates"
                for row in rows
            )
        )
        self.assertTrue(
            all("proximal to the site" in row.confidence_rationale for row in rows)
        )
        lundby = next(row for row in rows if row.site_label == "Lundby I")
        self.assertTrue(lundby.source_artifact_path.endswith("MOESM3_ESM.xlsx"))
        self.assertIn("A36:Y36", lundby.source_locator)
        self.assertIn("A41:Y41", lundby.source_locator)
        self.assertNotIn("sample_accession", lundby.source_locator)
        site_labels = {
            row.site_label for row in resolve_project_site_evidence("PRJEB75467")
        }
        self.assertEqual(
            site_labels - {row.site_label for row in rows}, {"Former Soviet Union"}
        )


if __name__ == "__main__":
    unittest.main()


def test_locality_coordinate_consensus_retains_source_owners(
    tmp_path,
    monkeypatch,
) -> None:
    from dataclasses import replace
    from itertools import permutations

    from bijux_pollenomics.adna.projects.evidence import coordinates
    from tests.unit.adna.projects.sample_master.recovery.test_coordinate_claims import (
        _row,
    )

    first = _row("58", "17", "row 1")
    second = replace(
        _row("59", "17", "row 2"),
        repo_stable_sample_id="PRJEB30282:S2",
    )
    monkeypatch.setattr(
        coordinates, "_project_evidence_context", lambda *_a, **_kw: ("", "", "", False)
    )

    def project(rows):
        monkeypatch.setattr(
            coordinates, "build_project_sample_master_rows", lambda *_: rows
        )
        return coordinates.resolve_project_coordinate_provenance(
            "PRJTEST", output_root=tmp_path
        )

    (refusal,) = project([first, second])
    assert refusal.mapping_posture == "refused_unresolved_location"
    assert (refusal.latitude_text, refusal.longitude_text) == ("", "")
    assert refusal.coordinate_claim_sample_ids == ("PRJEB30282:S1", "PRJEB30282:S2")
    assert project([second, first]) == (refusal,)

    compatible = replace(second, latitude_text="58.0")
    incomplete = replace(second, latitude_text="58.0", longitude_text="")
    for other in (compatible, incomplete):
        for ordered in permutations([first, other]):
            (consensus,) = project(ordered)
            assert consensus.mapping_posture == "mappable_point"
            assert (consensus.latitude_text, consensus.longitude_text) == ("58", "17")
            assert consensus.source_locator == "row 1"
            assert (
                consensus.coordinate_claim_sample_ids
                == refusal.coordinate_claim_sample_ids
            )

    nearby = replace(second, locality_text="B", latitude_text="58.0001")
    sites = project([first, nearby])
    assert {(site.site_label, site.latitude_text) for site in sites} == {
        ("A", "58"),
        ("B", "58.0001"),
    }


def test_retained_llano_disagreement_stays_with_its_sample_owners() -> None:
    from bijux_pollenomics.adna.projects.registry.localities import (
        resolve_project_locality_leads,
    )
    from bijux_pollenomics.adna.projects.sample_master import (
        build_project_sample_master_rows,
    )
    from tests.support.repository import REPOSITORY_ROOT

    root = REPOSITORY_ROOT / "data"
    project = "PRJEB90261"
    locality = "Llano del Sombrero"
    rows = [
        row
        for row in build_project_sample_master_rows(root, project)
        if row.locality_text == locality
    ]
    assert len({(row.latitude_text, row.longitude_text) for row in rows}) == 2
    (provenance,) = [
        item
        for item in resolve_project_coordinate_provenance(project, output_root=root)
        if item.site_label == locality
    ]
    assert provenance.mapping_posture == "refused_unresolved_location"
    assert set(provenance.coordinate_claim_sample_ids) == {
        row.repo_stable_sample_id for row in rows
    }
    (lead,) = [
        item
        for item in resolve_project_locality_leads(project, output_root=root)
        if item.locality_text == locality
    ]
    assert lead.latitude_text == lead.longitude_text == ""
