from __future__ import annotations

from datetime import date
from hashlib import md5
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pytest

from bijux_pollenomics.collection.contracts.summary import (
    validate_collection_summary_payload,
)
from bijux_pollenomics.collection.workflow.materialization.contracts import (
    write_data_contract_surfaces,
)
from bijux_pollenomics.collection.workflow.materialization.repository_snapshot import (
    build_repository_collection_summary,
    build_repository_source_counts,
    materialize_repository_source_summary_products,
)


class RepositorySnapshotUnitTests(unittest.TestCase):
    def test_repository_summary_separates_build_date_from_acquisition_date(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"
            receipt_path = output_root / "boundaries" / "raw" / "source_manifest.json"
            receipt_path.parent.mkdir(parents=True)
            receipt_path.write_text(
                json.dumps(
                    {
                        "schema_version": "natural-earth-boundary-receipt.v1",
                        "source": "Natural Earth",
                        "generated_on": "2026-09-04",
                    }
                ),
                encoding="utf-8",
            )

            with patch(
                "bijux_pollenomics.collection.workflow.materialization.reports.date"
            ) as current_date:
                current_date.today.return_value = date(2030, 2, 3)
                summary = build_repository_collection_summary(
                    output_root, version="v66"
                )

        self.assertEqual(summary.generated_on, "2030-02-03")
        self.assertEqual(
            summary.source_metadata["boundaries"].retrieved_on, "2026-09-04"
        )
        self.assertEqual(
            summary.source_provenance["boundaries"].retrieved_on, "2026-09-04"
        )
        self.assertEqual(
            summary.source_metadata["boundaries"].acquisition_method, "unavailable"
        )
        self.assertEqual(summary.source_metadata["aadr"].retrieved_on, "unavailable")

    def test_build_repository_source_counts_reads_existing_normalized_surfaces(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"
            (output_root / "aadr" / "v66").mkdir(parents=True, exist_ok=True)
            (output_root / "aadr" / "v66" / "release_manifest.json").write_text(
                "{}",
                encoding="utf-8",
            )
            (output_root / "landclim" / "normalized").mkdir(parents=True, exist_ok=True)
            (
                output_root / "landclim" / "normalized" / "landclim_summary.json"
            ).write_text(
                json.dumps(
                    {
                        "site_count": 4,
                        "grid_cell_count": 7,
                        "temporal_grid_feature_count": 13,
                    }
                ),
                encoding="utf-8",
            )
            (output_root / "neotoma" / "normalized").mkdir(parents=True, exist_ok=True)
            (
                output_root / "neotoma" / "normalized" / "nordic_pollen_sites.geojson"
            ).write_text(
                json.dumps(
                    {"type": "FeatureCollection", "features": [{"type": "Feature"}] * 2}
                ),
                encoding="utf-8",
            )
            (output_root / "sead" / "normalized").mkdir(parents=True, exist_ok=True)
            (
                output_root
                / "sead"
                / "normalized"
                / "nordic_environmental_sites.geojson"
            ).write_text(
                json.dumps(
                    {"type": "FeatureCollection", "features": [{"type": "Feature"}] * 3}
                ),
                encoding="utf-8",
            )
            (output_root / "raa" / "normalized").mkdir(parents=True, exist_ok=True)
            (
                output_root / "raa" / "normalized" / "sweden_archaeology_layer.json"
            ).write_text(
                json.dumps({"counts": {"all_published_sites": 11, "fornlamning": 5}}),
                encoding="utf-8",
            )
            (output_root / "svar" / "normalized").mkdir(parents=True, exist_ok=True)
            (output_root / "svar" / "normalized" / "svar_summary.json").write_text(
                json.dumps({"lake_count": 40565}),
                encoding="utf-8",
            )

            counts = build_repository_source_counts(output_root)

        self.assertEqual(counts["aadr_file_count"], 0)
        self.assertEqual(counts["landclim_site_count"], 4)
        self.assertEqual(counts["landclim_grid_cell_count"], 7)
        self.assertEqual(counts["landclim_temporal_grid_feature_count"], 13)
        self.assertEqual(counts["neotoma_point_count"], 2)
        self.assertEqual(counts["sead_point_count"], 3)
        self.assertEqual(counts["raa_total_site_count"], 11)
        self.assertEqual(counts["raa_heritage_site_count"], 5)
        self.assertEqual(counts["svar_lake_count"], 40565)

    def test_materialize_repository_source_summary_products_writes_only_owned_surfaces(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"
            normalized_root = output_root / "landclim" / "normalized"
            normalized_root.mkdir(parents=True)
            (normalized_root / "landclim_summary.json").write_text(
                json.dumps(
                    {
                        "site_count": 490,
                        "grid_cell_count": 77,
                        "temporal_grid_feature_count": 2_515,
                    }
                ),
                encoding="utf-8",
            )
            unrelated_path = output_root / "evidence_artifact_contracts.json"
            unrelated_path.write_text("sentinel", encoding="utf-8")

            summary = materialize_repository_source_summary_products(
                output_root, version="v66"
            )

            collection_payload = json.loads(
                (output_root / "collection_summary.json").read_text(encoding="utf-8")
            )
            matrix_payload = json.loads(
                (output_root / "source_family_evidence_stage_matrix.json").read_text(
                    encoding="utf-8"
                )
            )
            contract_payload = json.loads(
                (output_root / "source_family_contracts.json").read_text(
                    encoding="utf-8"
                )
            )
            unrelated_payload = unrelated_path.read_text(encoding="utf-8")

        landclim_row = next(
            row for row in matrix_payload["rows"] if row["source_key"] == "landclim"
        )
        self.assertEqual(summary.landclim_site_count, 490)
        self.assertEqual(summary.landclim_grid_cell_count, 77)
        self.assertEqual(summary.landclim_temporal_grid_feature_count, 2_515)
        self.assertEqual(collection_payload["landclim_site_count"], 490)
        self.assertEqual(collection_payload["landclim_grid_cell_count"], 77)
        self.assertEqual(
            collection_payload["landclim_temporal_grid_feature_count"], 2_515
        )
        self.assertEqual(
            landclim_row["coverage_metrics"],
            {
                "landclim_site_count": None,
                "landclim_grid_cell_count": None,
                "landclim_temporal_grid_feature_count": None,
            },
        )
        self.assertIn(
            "unavailable_governed_coverage_metrics", landclim_row["blocking_reasons"]
        )
        landclim_contract = next(
            row for row in contract_payload["rows"] if row["source_key"] == "landclim"
        )
        self.assertEqual(
            landclim_contract["coverage_metric_keys"],
            [
                "landclim_site_count",
                "landclim_grid_cell_count",
                "landclim_temporal_grid_feature_count",
            ],
        )
        self.assertEqual(unrelated_payload, "sentinel")

    def test_build_repository_collection_summary_adds_contract_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"
            for relative_path in (
                "aadr/v66/release_manifest.json",
                "boundaries/raw/sweden.geojson",
                "boundaries/raw/denmark.geojson",
                "boundaries/raw/norway.geojson",
                "boundaries/raw/finland.geojson",
                "boundaries/normalized/nordic_country_boundaries.geojson",
                "landclim/raw/landclim_sources.json",
                "landclim/normalized/landclim_summary.json",
                "landclim/normalized/nordic_pollen_site_sequences.geojson",
                "landclim/normalized/nordic_reveals_grid_cells.geojson",
                "neotoma/raw/neotoma_pollen_sites.json",
                "neotoma/normalized/nordic_pollen_sites.geojson",
                "raa/raw/fornsok_domains.json",
                "raa/normalized/sweden_archaeology_layer.json",
                "sead/raw/nordic_sites.json",
                "sead/normalized/nordic_environmental_sites.geojson",
                "svar/raw/svar_lake_registry_manifest.json",
                "svar/normalized/svar_summary.json",
                "svar/normalized/sweden_lake_registry.geojson",
                "adna/governance/source_library/project_registry.json",
                "adna/governance/source_library/projects/PRJTEST/bundle_manifest.json",
                "adna/governance/source_library/projects/PRJTEST/intake_dossier.json",
                "adna/governance/source_library/projects/PRJTEST/curation_note.md",
                "adna/governance/source_library/projects/PRJTEST/sample_master.json",
                "adna/governance/source_library/projects/PRJTEST/sample_master.csv",
                "adna/governance/source_library/projects/PRJTEST/sample_sites.json",
                "adna/governance/source_library/projects/PRJTEST/sample_sites.csv",
                "adna/governance/source_library/projects/PRJTEST/locality_worksheet.json",
                "adna/governance/source_library/projects/PRJTEST/locality_worksheet.csv",
                "adna/governance/source_library/projects/PRJTEST/sample_locality_evidence.json",
                "adna/governance/source_library/projects/PRJTEST/sample_locality_evidence.csv",
                "adna/governance/source_library/projects/PRJTEST/sample_chronology.json",
                "adna/governance/source_library/projects/PRJTEST/sample_chronology.csv",
                "adna/governance/source_library/projects/PRJTEST/sample_chronology_evidence.json",
                "adna/governance/source_library/projects/PRJTEST/sample_chronology_evidence.csv",
                "adna/governance/source_library/projects/PRJTEST/sample_chronology_provenance.json",
                "adna/governance/source_library/projects/PRJTEST/sample_chronology_provenance.csv",
                "adna/governance/animal_sample_foundation_truth.json",
                "adna/species/homo_sapiens/normalized/placeholder.json",
                "adna/species/homo_sapiens/review/placeholder.json",
                "adna/species/equus_caballus/normalized/sample_records.json",
                "adna/final/atlas/animal_atlas_point_candidates.json",
            ):
                path = output_root / relative_path
                path.parent.mkdir(parents=True, exist_ok=True)
                if path.name == "landclim_summary.json":
                    path.write_text(
                        json.dumps({"site_count": 1, "grid_cell_count": 1}),
                        encoding="utf-8",
                    )
                elif path.suffix == ".geojson":
                    path.write_text(json.dumps({"features": []}), encoding="utf-8")
                elif path.name == "sweden_archaeology_layer.json":
                    path.write_text(
                        json.dumps(
                            {"counts": {"all_published_sites": 1, "fornlamning": 1}}
                        ),
                        encoding="utf-8",
                    )
                elif path.name == "svar_summary.json":
                    path.write_text(
                        json.dumps({"lake_count": 40565}),
                        encoding="utf-8",
                    )
                else:
                    path.write_text("{}", encoding="utf-8")

            summary = build_repository_collection_summary(output_root, version="v66")

        self.assertIn("source_family_contracts", summary.contract_artifacts)
        self.assertIn(
            "source_spatiotemporal_posture_registry", summary.contract_artifacts
        )
        self.assertTrue(summary.source_family_state_rows)

    def test_write_data_contract_surfaces_refuses_unmaterialized_svar_metrics(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"
            for relative_path in (
                "aadr/v66/release_manifest.json",
                "boundaries/raw/sweden.geojson",
                "boundaries/raw/denmark.geojson",
                "boundaries/raw/norway.geojson",
                "boundaries/raw/finland.geojson",
                "boundaries/normalized/nordic_country_boundaries.geojson",
                "landclim/raw/landclim_sources.json",
                "landclim/normalized/landclim_summary.json",
                "landclim/normalized/nordic_pollen_site_sequences.geojson",
                "landclim/normalized/nordic_reveals_grid_cells.geojson",
                "neotoma/raw/neotoma_pollen_sites.json",
                "neotoma/normalized/nordic_pollen_sites.geojson",
                "raa/raw/fornsok_domains.json",
                "raa/normalized/sweden_archaeology_layer.json",
                "sead/raw/nordic_sites.json",
                "sead/normalized/nordic_environmental_sites.geojson",
                "svar/raw/svar_lake_registry_manifest.json",
                "svar/normalized/svar_summary.json",
                "svar/normalized/sweden_lake_registry.geojson",
                "adna/governance/source_library/project_registry.json",
                "adna/governance/source_library/projects/PRJTEST/bundle_manifest.json",
                "adna/governance/source_library/projects/PRJTEST/intake_dossier.json",
                "adna/governance/source_library/projects/PRJTEST/curation_note.md",
                "adna/governance/source_library/projects/PRJTEST/sample_master.json",
                "adna/governance/source_library/projects/PRJTEST/sample_master.csv",
                "adna/governance/source_library/projects/PRJTEST/sample_sites.json",
                "adna/governance/source_library/projects/PRJTEST/sample_sites.csv",
                "adna/governance/source_library/projects/PRJTEST/locality_worksheet.json",
                "adna/governance/source_library/projects/PRJTEST/locality_worksheet.csv",
                "adna/governance/source_library/projects/PRJTEST/sample_locality_evidence.json",
                "adna/governance/source_library/projects/PRJTEST/sample_locality_evidence.csv",
                "adna/governance/source_library/projects/PRJTEST/sample_chronology.json",
                "adna/governance/source_library/projects/PRJTEST/sample_chronology.csv",
                "adna/governance/source_library/projects/PRJTEST/sample_chronology_evidence.json",
                "adna/governance/source_library/projects/PRJTEST/sample_chronology_evidence.csv",
                "adna/governance/source_library/projects/PRJTEST/sample_chronology_provenance.json",
                "adna/governance/source_library/projects/PRJTEST/sample_chronology_provenance.csv",
                "adna/governance/animal_sample_foundation_truth.json",
                "adna/species/homo_sapiens/normalized/placeholder.json",
                "adna/species/homo_sapiens/review/placeholder.json",
                "adna/species/equus_caballus/normalized/sample_records.json",
                "adna/final/atlas/animal_atlas_point_candidates.json",
            ):
                path = output_root / relative_path
                path.parent.mkdir(parents=True, exist_ok=True)
                if path.name == "landclim_summary.json":
                    path.write_text(
                        json.dumps({"site_count": 1, "grid_cell_count": 1}),
                        encoding="utf-8",
                    )
                elif path.suffix == ".geojson":
                    path.write_text(json.dumps({"features": []}), encoding="utf-8")
                elif path.name == "sweden_archaeology_layer.json":
                    path.write_text(
                        json.dumps(
                            {"counts": {"all_published_sites": 1, "fornlamning": 1}}
                        ),
                        encoding="utf-8",
                    )
                elif path.name == "svar_summary.json":
                    path.write_text(
                        json.dumps({"lake_count": 40565}),
                        encoding="utf-8",
                    )
                else:
                    path.write_text("{}", encoding="utf-8")

            summary = build_repository_collection_summary(output_root, version="v66")
            write_data_contract_surfaces(summary)

            matrix = json.loads(
                (output_root / "source_family_evidence_stage_matrix.json").read_text(
                    encoding="utf-8"
                )
            )
            posture_registry = json.loads(
                (output_root / "source_spatiotemporal_posture_registry.json").read_text(
                    encoding="utf-8"
                )
            )
            svar_row = next(
                row for row in matrix["rows"] if row["source_key"] == "svar"
            )
            neotoma_row = next(
                row
                for row in posture_registry["rows"]
                if row["source_key"] == "neotoma"
            )

        self.assertIsNone(svar_row["coverage_metrics"]["svar_lake_count"])
        self.assertEqual(svar_row["authority_status"], "refused")
        self.assertIn(
            "unavailable_governed_coverage_metrics", svar_row["blocking_reasons"]
        )
        self.assertEqual(
            neotoma_row["temporal_support_posture"],
            "unresolved",
        )


if __name__ == "__main__":
    unittest.main()


def test_versioned_summary_binds_source_rows_even_with_equal_license(
    tmp_path: Path,
) -> None:
    summary = materialize_repository_source_summary_products(tmp_path)
    payload = json.loads(summary.summary_path.read_bytes())
    validate_collection_summary_payload(payload)

    left, right = "landclim", "neotoma"
    assert (
        payload["source_metadata"][left]["license"]
        == payload["source_metadata"][right]["license"]
    )
    for section in (
        "source_metadata",
        "source_hashes",
        "source_provenance",
        "source_traceability",
        "source_replacement_rules",
    ):
        original = payload[section][left]
        payload[section][left] = payload[section][right]
        with pytest.raises(ValueError, match="different source identity"):
            validate_collection_summary_payload(payload)
        payload[section][left] = original
    payload["source_hashes"][left]["snapshot_sha256"] = "f" * 64
    with pytest.raises(ValueError, match="snapshot_sha256 disagrees"):
        validate_collection_summary_payload(payload)


@pytest.mark.parametrize("value", [False, 1.5, "1", -1, None])
def test_saved_count_boundary_rejects_inexact_declarations(
    tmp_path: Path, value: object
) -> None:
    summary = tmp_path / "landclim/normalized/landclim_summary.json"
    summary.parent.mkdir(parents=True)
    summary.write_text(json.dumps({"site_count": value}), encoding="utf-8")
    with pytest.raises(
        ValueError, match="landclim_site_count must be a nonnegative integer"
    ):
        build_repository_source_counts(tmp_path)


@pytest.mark.parametrize(
    "relative,member,document",
    [
        (
            "landclim/normalized/landclim_summary.json",
            "site_count",
            '{"site_count":0,"site_count":2}',
        ),
        (
            "raa/normalized/sweden_archaeology_layer.json",
            "all_published_sites",
            '{"counts":{"all_published_sites":0,"all_published_sites":2}}',
        ),
        (
            "svar/normalized/svar_summary.json",
            "lake_count",
            '{"lake_count":0,"lake_count":2}',
        ),
    ],
)
def test_snapshot_refuses_ambiguous_source_count_members(
    tmp_path: Path, relative: str, member: str, document: str
) -> None:
    source = tmp_path / relative
    source.parent.mkdir(parents=True)
    source.write_text(document, encoding="utf-8")
    original = source.read_bytes()
    with pytest.raises(ValueError, match=f"duplicate source count member: {member}"):
        build_repository_source_counts(tmp_path)
    assert source.read_bytes() == original


def test_snapshot_preserves_explicit_zero_and_missing_count_documents(
    tmp_path: Path,
) -> None:
    paths = (
        ("landclim/normalized/landclim_summary.json", '{"site_count":0}'),
        (
            "raa/normalized/sweden_archaeology_layer.json",
            '{"counts":{"all_published_sites":0}}',
        ),
        ("svar/normalized/svar_summary.json", '{"lake_count":0}'),
    )
    assert build_repository_source_counts(tmp_path)["svar_lake_count"] == 0
    for relative, document in paths:
        source = tmp_path / relative
        source.parent.mkdir(parents=True)
        source.write_text(document, encoding="utf-8")
    counts = build_repository_source_counts(tmp_path)
    assert (
        counts["landclim_site_count"],
        counts["raa_total_site_count"],
        counts["svar_lake_count"],
    ) == (0, 0, 0)


def test_snapshot_distinguishes_release_members_and_unavailable_features(
    tmp_path: Path,
) -> None:
    for version, dataset in (("v66", "1240k"), ("v65", "ho")):
        release = tmp_path / "aadr" / version
        filename = f"{version}.{dataset}.aadr.PUB.anno"
        panel = release / dataset / filename
        panel.parent.mkdir(parents=True)
        raw = f"retained {version} panel\n".encode()
        panel.write_bytes(raw)
        (release / "release_manifest.json").write_text(
            json.dumps(
                {
                    "source": "AADR",
                    "requested_version": version,
                    "downloaded_files": [f"{dataset}/{filename}"],
                    "anno_files": [
                        {
                            "dataset_name": dataset,
                            "filename": filename,
                            "filesize": len(raw),
                            "md5": md5(raw, usedforsecurity=False).hexdigest(),
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
    (tmp_path / "aadr/reference.txt").write_text("auxiliary", encoding="utf-8")
    source = tmp_path / "neotoma/normalized/nordic_pollen_sites.geojson"
    source.parent.mkdir(parents=True)

    def report(features: list[object]) -> tuple[int, int | None]:
        source.write_text(
            json.dumps({"type": "FeatureCollection", "features": features}),
            encoding="utf-8",
        )
        result = build_repository_collection_summary(tmp_path, version="v66")
        assert result.aadr_file_count == 1
        metrics = next(
            row.coverage_metrics
            for row in result.source_family_state_rows
            if row.source_key == "neotoma"
        )
        return result.neotoma_point_count, metrics["neotoma_point_count"]

    assert report([]) == (0, 0)
    assert report([{"type": "Feature"}, False, None]) == (0, None)
    assert report([{"type": "Feature"}]) == (1, 1)
    assert (
        build_repository_source_counts(tmp_path, version="v65")["aadr_file_count"] == 1
    )
    assert (
        build_repository_source_counts(tmp_path, version="v64")["aadr_file_count"] == 0
    )


def test_current_bare_or_mismatched_nested_summary_records_refuse(
    tmp_path: Path,
) -> None:
    from copy import deepcopy

    result = materialize_repository_source_summary_products(tmp_path)
    valid = json.loads(result.summary_path.read_bytes())
    validate_collection_summary_payload(valid)
    for section, key, value in (
        ("source_hashes", "normalized_sha256", None),
        ("source_metadata", "retrieved_on", None),
        ("source_provenance", "snapshot_root", "other-root"),
        ("source_traceability", "dispute_token", None),
        ("source_replacement_rules", "final_output_root", "other-root"),
    ):
        payload = deepcopy(valid)
        payload[section]["aadr"][key] = value
        with pytest.raises(ValueError, match="aadr"):
            validate_collection_summary_payload(payload)
    payload = deepcopy(valid)
    payload["source_provenance"]["aadr"] = None
    with pytest.raises(ValueError, match="provenance.*malformed"):
        validate_collection_summary_payload(payload)
    payload = deepcopy(valid)
    payload["contract_artifacts"]["evidence_artifact_contracts"] = None
    with pytest.raises(
        ValueError, match="contract artifact path.*evidence_artifact_contracts"
    ):
        validate_collection_summary_payload(payload)


@pytest.mark.parametrize("legacy_tag", [None, "source-inventory-nul.v1"])
def test_versioned_hash_owner_cannot_be_reinterpreted_as_legacy(
    tmp_path: Path, legacy_tag: str | None
) -> None:
    """Removing or replacing version tags must not weaken the owner contract."""
    payload = json.loads(
        materialize_repository_source_summary_products(
            tmp_path
        ).summary_path.read_bytes()
    )
    for section in ("source_hashes", "source_provenance", "source_traceability"):
        if legacy_tag is None:
            del payload[section]["aadr"]["inventory_encoding"]
        else:
            payload[section]["aadr"]["inventory_encoding"] = legacy_tag
    with pytest.raises(ValueError, match="legacy.*owner"):
        validate_collection_summary_payload(payload)
