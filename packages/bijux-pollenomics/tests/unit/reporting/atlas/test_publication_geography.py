from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pytest

from bijux_pollenomics.reporting.bundles.paths import (
    build_atlas_bundle_paths,
    serialize_publication_path,
)
from bijux_pollenomics.reporting.bundles.published_reports import (
    _require_valid_geography_subsets,
    publish_published_reports_tree,
)
from bijux_pollenomics.reporting.bundles.summary_builders import (
    build_published_reports_summary,
)
from bijux_pollenomics.reporting.geography import (
    GeographicScope,
    build_geography_onboarding_contract,
    build_published_geography_plan,
    infer_publication_scope,
    render_geography_onboarding_contract_markdown,
)
from bijux_pollenomics.reporting.models import (
    CountryReport,
    MultiCountryMapReport,
    PublishedReportsReport,
)


class PublicationGeographyTests(unittest.TestCase):
    def test_geography_subset_validation_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "Sweden"):
            _require_valid_geography_subsets(
                [
                    {
                        "scope": "Sweden",
                        "country_subset_ok": True,
                        "animal_subset_ok": False,
                        "human_subset_ok": True,
                    }
                ]
            )

    def test_publication_paths_do_not_expose_build_machine_prefixes(self) -> None:
        self.assertEqual(
            serialize_publication_path(
                Path("/private/build/docs/report/world"),
                publication_root=Path("/private/build/docs/report"),
            ),
            "docs/report/world",
        )
        self.assertEqual(
            serialize_publication_path(
                Path("/private/build/report-output"),
                publication_root=Path("/private/build/report-output"),
            ),
            ".",
        )

    def test_infer_publication_scope_prefers_narrowest_governed_region(self) -> None:
        nordic_scope = infer_publication_scope(("Sweden",))
        europe_plus_scope = infer_publication_scope(("Germany",))
        world_scope = infer_publication_scope(("Japan",))

        self.assertEqual(nordic_scope.key, "nordic")
        self.assertEqual(nordic_scope.kind, "region")
        self.assertEqual(europe_plus_scope.key, "europe_plus")
        self.assertEqual(europe_plus_scope.kind, "region")
        self.assertEqual(world_scope.key, "world")
        self.assertEqual(world_scope.kind, "world")

    def test_build_published_geography_plan_defines_world_region_country_lineage(
        self,
    ) -> None:
        plan = build_published_geography_plan(
            ("Sweden", "Norway", "Finland", "Denmark", "Germany")
        )

        self.assertEqual(plan.world_scope.output_dir_parts, ("world",))
        self.assertEqual(
            [scope.output_dir_parts for scope in plan.regional_scopes],
            [("regions", "europe-plus"), ("regions", "nordic")],
        )
        self.assertEqual(
            plan.country_scopes[0].output_dir_parts, ("countries", "sweden")
        )
        germany_scope = next(
            scope for scope in plan.country_scopes if scope.label == "Germany"
        )
        self.assertEqual(germany_scope.parent_key, "europe_plus")

    def test_geography_onboarding_contract_covers_code_data_docs_and_tests(
        self,
    ) -> None:
        payload = build_geography_onboarding_contract(
            published_countries=("Sweden", "Norway", "Finland", "Denmark")
        )
        markdown = render_geography_onboarding_contract_markdown(payload)

        self.assertEqual(
            payload["schema_version"], "publication-country-onboarding-contract.v1"
        )
        self.assertEqual(payload["example_country"], "Germany")
        for field in (
            "code_contracts",
            "data_contracts",
            "docs_contracts",
            "test_contracts",
        ):
            contracts = payload[field]
            assert isinstance(contracts, list)
            self.assertEqual(len(contracts), 3)
        self.assertIn("Country Publication Onboarding", markdown)

    def test_build_published_reports_summary_exposes_world_region_and_country_bundles(
        self,
    ) -> None:
        plan = build_published_geography_plan(("Sweden", "Norway"))
        report = MultiCountryMapReport(
            title="World Evidence Surface",
            slug="world",
            version="v66",
            generated_on="2026-05-09",
            countries=("Sweden", "Norway"),
            country_sample_counts={"Sweden": 1, "Norway": 1},
            total_unique_samples=2,
            output_dir=Path("/tmp/docs/report/world"),
            scope_key="world",
            scope_label="World",
            scope_kind="world",
        )
        published = build_published_reports_summary(
            report=PublishedReportsReport(
                version="v66",
                generated_on="2026-05-09",
                countries=("Sweden", "Norway"),
                shared_map_dir=Path("/tmp/docs/report/world"),
                country_output_dirs=(
                    Path("/tmp/docs/report/countries/sweden"),
                    Path("/tmp/docs/report/countries/norway"),
                ),
                summary_path=Path("/tmp/docs/report/published_reports_summary.json"),
                regional_output_dirs=(
                    Path("/tmp/docs/report/regions/europe-plus"),
                    Path("/tmp/docs/report/regions/nordic"),
                ),
                country_output_root=Path("/tmp/docs/report/countries"),
            ),
            map_report=report,
            plan=plan,
            scientific_artifacts={
                "animal_output_honesty_json": "animal_output_honesty.json"
            },
            repository_truth_artifacts={
                "repository_truth_posture_json": "repository_truth_posture.json"
            },
        )

        geography_bundles = published["geography_bundles"]
        assert isinstance(geography_bundles, dict)
        world_bundle = geography_bundles["world"]
        assert isinstance(world_bundle, dict)
        self.assertEqual(world_bundle["slug"], "world")
        self.assertEqual(published["shared_map_dir"], "docs/report/world")
        self.assertEqual(
            published["regional_output_dirs"],
            ["docs/report/regions/europe-plus", "docs/report/regions/nordic"],
        )
        self.assertEqual(
            published["country_output_dirs"],
            ["docs/report/countries/sweden", "docs/report/countries/norway"],
        )
        self.assertEqual(
            published["summary_path"],
            "docs/report/published_reports_summary.json",
        )
        regions = geography_bundles["regions"]
        assert isinstance(regions, dict)
        self.assertIn("europe-plus", regions)
        self.assertIn("nordic", regions)
        artifacts = published["artifacts"]
        assert isinstance(artifacts, dict)
        country_bundles = artifacts["country_bundles"]
        assert isinstance(country_bundles, dict)
        sweden_bundle = country_bundles["sweden"]
        assert isinstance(sweden_bundle, dict)
        self.assertEqual(
            sweden_bundle["parent_scope"],
            "nordic",
        )
        self.assertEqual(
            artifacts["publication_geography_registry_json"],
            "publication_geography_registry.json",
        )

    def test_geography_packets_precede_refusal_of_unqualified_science_fixture(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            staging_output_root = Path(tmp) / "staging"
            output_root = Path(tmp) / "isolated" / "report"
            published_output_root = Path("docs/report")
            version_dir = Path(tmp) / "v66"
            version_dir.mkdir(parents=True, exist_ok=True)
            observed_published_dirs: list[Path] = []
            observed_docs_roots: list[Path] = []
            observed_sustainability_roots: list[Path] = []

            def write_summary_json(path: Path, payload: dict[str, object]) -> None:
                path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

            def fake_publish_foundation_outputs(
                output_root: Path, *, docs_root: Path, **_: object
            ) -> dict[str, str]:
                observed_docs_roots.append(docs_root)
                (output_root / "animal_publication_release_gate.json").write_text(
                    json.dumps({"overall_ok": True}), encoding="utf-8"
                )
                return {
                    "animal_publication_release_gate_json": (
                        "animal_publication_release_gate.json"
                    )
                }

            def fake_publish_repository_truth_outputs(
                output_root: Path, *, docs_root: Path, **_: object
            ) -> dict[str, str]:
                observed_docs_roots.append(docs_root)
                self.assertTrue((output_root / "animal_output_audit.json").is_file())
                (output_root / "repository_claim_audit.json").write_text(
                    json.dumps({"overall_ok": True}), encoding="utf-8"
                )
                return {
                    "repository_truth_posture_json": "repository_truth_posture.json"
                }

            def fake_publish_sustainability(
                output_root: Path, *, docs_root: Path, **_: object
            ) -> None:
                observed_docs_roots.append(docs_root)
                self.assertTrue(
                    (output_root / "published_reports_summary.json").is_file()
                )
                self.assertTrue(
                    (output_root / "report_surface_registry.json").is_file()
                )
                observed_sustainability_roots.append(output_root)

            def fake_generate_multi_country_map_fn(
                *,
                version_dir: Path,
                countries: tuple[str, ...],
                output_dir: Path,
                title: str,
                slug: str,
                context_root: Path | None,
                published_output_dir: Path | None,
                geography_scope: GeographicScope,
            ) -> MultiCountryMapReport:
                del version_dir, context_root
                assert published_output_dir is not None
                observed_published_dirs.append(published_output_dir)
                output_dir.mkdir(parents=True, exist_ok=True)
                build_atlas_bundle_paths(output_dir, slug, "v66")
                (output_dir / "README.md").write_text(f"# {title}\n", encoding="utf-8")
                (output_dir / f"{slug}_map.html").write_text(
                    "<html></html>", encoding="utf-8"
                )
                (output_dir / f"{slug}_bundle.json").write_text("{}", encoding="utf-8")
                (output_dir / f"{slug}_summary.json").write_text("{}", encoding="utf-8")
                (output_dir / f"{slug}_samples.geojson").write_text(
                    json.dumps(
                        {
                            "type": "FeatureCollection",
                            "features": [
                                {
                                    "properties": {
                                        "genetic_id": f"human:{country.lower()}"
                                    }
                                }
                                for country in countries
                            ],
                        }
                    ),
                    encoding="utf-8",
                )
                (output_dir / f"{slug}_animal_atlas_evidence.json").write_text(
                    json.dumps(
                        {
                            "schema_version": "animal-atlas-evidence-rows.v1",
                            "rows": [
                                {"evidence_row_id": (f"animal:{country.lower()}")}
                                for country in countries
                            ],
                        }
                    ),
                    encoding="utf-8",
                )
                return MultiCountryMapReport(
                    title=title,
                    slug=slug,
                    version="v66",
                    generated_on="2026-05-09",
                    countries=tuple(countries),
                    country_sample_counts=dict.fromkeys(countries, 1),
                    total_unique_samples=len(countries),
                    output_dir=published_output_dir,
                    scope_key=geography_scope.key,
                    scope_label=geography_scope.label,
                    scope_kind=geography_scope.kind,
                    parent_scope_key=geography_scope.parent_key,
                )

            def fake_generate_country_report_fn(
                *,
                version_dir: Path,
                country: str,
                output_dir: Path,
                map_reference: tuple[str, str],
                published_output_dir: Path | None,
                context_root: Path | None,
            ) -> CountryReport:
                del version_dir, context_root
                assert published_output_dir is not None
                observed_published_dirs.append(published_output_dir)
                output_dir.mkdir(parents=True, exist_ok=True)
                (output_dir / f"{country.lower()}_aadr_v66_samples.geojson").write_text(
                    json.dumps(
                        {
                            "type": "FeatureCollection",
                            "features": [
                                {
                                    "properties": {
                                        "genetic_id": f"human:{country.lower()}"
                                    }
                                }
                            ],
                        }
                    ),
                    encoding="utf-8",
                )
                (output_dir / "README.md").write_text(
                    f"map={map_reference[1] if map_reference else ''}\n",
                    encoding="utf-8",
                )
                (
                    output_dir / f"{country.lower()}_animal_adna_v66_summary.json"
                ).write_text(
                    json.dumps(
                        {
                            "sample_rows": [
                                {"evidence_row_id": f"animal:{country.lower()}"}
                            ]
                        }
                    ),
                    encoding="utf-8",
                )
                return CountryReport(
                    country=country,
                    version="v66",
                    generated_on="2026-05-09",
                    total_unique_samples=1,
                    total_unique_localities=1,
                    dataset_row_counts={"1240k": 1},
                    samples=(),
                    localities=(),
                    output_dir=published_output_dir,
                )

            with (
                patch(
                    "bijux_pollenomics.reporting.bundles.published_reports.publish_public_animal_reporting_outputs",
                    return_value={
                        "animal_country_species_coverage_json": "animal_country_species_coverage.json"
                    },
                ),
                patch(
                    "bijux_pollenomics.reporting.bundles.published_reports.publish_animal_foundation_outputs",
                    side_effect=fake_publish_foundation_outputs,
                ),
                patch(
                    "bijux_pollenomics.reporting.bundles.published_reports.publish_repository_truth_outputs",
                    side_effect=fake_publish_repository_truth_outputs,
                ),
                patch(
                    "bijux_pollenomics.reporting.bundles.published_reports.publish_repository_output_sustainability_review",
                    side_effect=fake_publish_sustainability,
                ),
                patch(
                    "bijux_pollenomics.reporting.bundles.published_reports.build_public_animal_output_audit",
                    return_value={"rows": [], "report_root": str(output_root)},
                ),
                patch(
                    "bijux_pollenomics.reporting.bundles.published_reports.render_public_animal_output_audit_markdown",
                    return_value="# audit\n",
                ),
                self.assertRaisesRegex(
                    ValueError,
                    "Scientific qualification evidence changed: docs/report/animal_output_audit.json",
                ),
            ):
                publish_published_reports_tree(
                    staging_output_root,
                    version_dir=version_dir,
                    output_root=output_root,
                    published_output_root=published_output_root,
                    normalized_countries=("Sweden", "Norway"),
                    title="Comparative World Evidence",
                    atlas_slug="Comparative World",
                    context_root=Path(tmp) / "data",
                    build_atlas_bundle_paths_fn=build_atlas_bundle_paths,
                    build_published_reports_summary_fn=build_published_reports_summary,
                    generate_country_report_fn=fake_generate_country_report_fn,
                    generate_multi_country_map_fn=fake_generate_multi_country_map_fn,
                    slugify_fn=lambda value: value.lower().replace(" ", "-"),
                    write_summary_json_fn=write_summary_json,
                )

            self.assertFalse((staging_output_root / "index.md").exists())
            self.assertEqual(len(observed_published_dirs), 5)
            self.assertEqual(
                observed_docs_roots,
                [Path("docs"), Path("docs")],
            )
            self.assertEqual(observed_sustainability_roots, [])
            self.assertTrue(
                all(
                    directory.is_relative_to(published_output_root)
                    for directory in observed_published_dirs
                )
            )
            self.assertTrue(
                (staging_output_root / "publication_geography_registry.json").is_file()
            )
            self.assertTrue(
                (staging_output_root / "world" / "comparative-world_map.html").is_file()
            )
            self.assertEqual(
                (staging_output_root / "world" / "README.md").read_text(
                    encoding="utf-8"
                ),
                "# Comparative World Evidence\n",
            )
            self.assertTrue(
                (
                    staging_output_root / "publication_geography_subset_validation.json"
                ).is_file()
            )
            self.assertTrue(
                (
                    staging_output_root / "publication_country_onboarding_contract.json"
                ).is_file()
            )
            subset_validation = json.loads(
                (
                    staging_output_root / "publication_geography_subset_validation.json"
                ).read_text(encoding="utf-8")
            )
            self.assertTrue(
                all(row["animal_subset_ok"] for row in subset_validation["rows"])
            )
            self.assertIn(
                "../../regions/nordic/nordic_map.html",
                (staging_output_root / "countries" / "sweden" / "README.md").read_text(
                    encoding="utf-8"
                ),
            )


def test_report_summary_relocates_without_collapsing_product_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan = build_published_geography_plan(("Sweden",))
    map_report = MultiCountryMapReport(
        title="World Evidence Surface",
        slug="world",
        version="v81",
        generated_on="2030-04-01",
        countries=("Sweden",),
        country_sample_counts={"Sweden": 0},
        total_unique_samples=0,
        output_dir=Path("world"),
    )

    def publish(root: Path) -> dict[str, object]:
        report = PublishedReportsReport(
            version="v81",
            generated_on="2030-04-01",
            countries=("Sweden",),
            shared_map_dir=root / "world",
            summary_path=root / "published_reports_summary.json",
            regional_output_dirs=(root / "region/nordic/report",),
            country_output_dirs=(root / "country/sweden/report",),
            country_output_root=root / "country",
        )
        monkeypatch.chdir(root.parent)
        return build_published_reports_summary(
            report, replace(map_report, output_dir=report.shared_map_dir), plan=plan
        )

    first = tmp_path / "first-checkout/custom-output"
    second = tmp_path / "second-checkout/other-output"
    first.mkdir(parents=True)
    second.mkdir(parents=True)
    output = publish(first)
    assert output == publish(second)
    assert str(tmp_path) not in json.dumps(output)
    assert output["regional_output_dirs"] == ["region/nordic/report"]
    assert output["country_output_dirs"] == ["country/sweden/report"]
    with pytest.raises(ValueError, match="outside its publication root"):
        serialize_publication_path(second / "report", publication_root=first)
    with pytest.raises(ValueError, match="outside its publication root"):
        serialize_publication_path(first / "../report", publication_root=first)
