from __future__ import annotations

from pathlib import Path
import tempfile
from typing import Any

import pytest

from bijux_pollenomics.reporting.adna.foundation_outputs.drift import (
    build_animal_cross_surface_drift_report,
)
from bijux_pollenomics.reporting.adna.foundation_outputs.recovery import (
    build_animal_intake_recovery_review,
    build_animal_sample_database_review,
)
from bijux_pollenomics.reporting.adna.foundation_outputs.release import (
    _unsupported_numeric_chronology_exposed,
    build_animal_publication_release_gate,
)
from bijux_pollenomics.reporting.adna.foundation_outputs.review import (
    build_animal_foundation_review_packet,
    build_animal_point_evidence_review,
    build_animal_project_publication_gap_review,
    build_animal_scientific_caveat_ledger,
)
from bijux_pollenomics.reporting.adna.foundation_outputs.validation import (
    build_animal_foundation_validation_report,
)

from ..support import AnimalFoundationOutputsTestCase

pytestmark = pytest.mark.generated_artifacts


class AnimalPublicationPostureTests(AnimalFoundationOutputsTestCase):
    def test_release_gate_uses_fallback_only_for_missing_precision_posture(
        self,
    ) -> None:
        for missing in (None, "", "  "):
            with self.subTest(missing=missing):
                payload = {
                    "chronology_precision_posture": missing,
                    "precision_posture": "sample_precise_point",
                    "time_mean_bp": 100,
                }
                self.assertFalse(_unsupported_numeric_chronology_exposed(payload))
                payload["precision_posture"] = "broad_period_only"
                self.assertTrue(_unsupported_numeric_chronology_exposed(payload))

        for explicit in ("unresolved", 12, False):
            with self.subTest(explicit=explicit):
                self.assertTrue(
                    _unsupported_numeric_chronology_exposed(
                        {
                            "chronology_precision_posture": explicit,
                            "precision_posture": "sample_precise_point",
                            "time_mean_bp": 100,
                        }
                    )
                )

    def test_release_gate_accepts_only_governed_numeric_precision_postures(
        self,
    ) -> None:
        assert not _unsupported_numeric_chronology_exposed(
            {
                "precision_posture": "contextual_interval",
                "time_start_bp": 100,
                "time_end_bp": 200,
            }
        )
        assert not _unsupported_numeric_chronology_exposed(
            {
                "precision_posture": "sample_approximate_or_modeled",
                "time_start_bp": 100,
                "time_end_bp": 200,
            }
        )
        assert _unsupported_numeric_chronology_exposed(
            {
                "precision_posture": "broad_period_only",
                "time_start_bp": 100,
                "time_end_bp": 200,
            }
        )
        assert _unsupported_numeric_chronology_exposed(
            {"time_start_bp": 100, "time_end_bp": 200}
        )
        assert not _unsupported_numeric_chronology_exposed(
            {"precision_posture": "broad_period_only"}
        )

    def test_foundation_review_and_release_gate_keep_public_posture_honest(
        self,
    ) -> None:
        validation_payload = build_animal_foundation_validation_report(
            data_root=self.data_root,
            report_root=self.report_root,
        )
        drift_payload = build_animal_cross_surface_drift_report(
            data_root=self.data_root,
            report_root=self.report_root,
        )
        caveat_payload = build_animal_scientific_caveat_ledger(self.data_root)
        point_payload = build_animal_point_evidence_review(
            data_root=self.data_root,
            report_root=self.report_root,
        )
        absence_payload = build_animal_project_publication_gap_review(
            data_root=self.data_root,
            report_root=self.report_root,
        )
        review_payload = build_animal_foundation_review_packet(
            data_root=self.data_root,
            report_root=self.report_root,
            validation_payload=validation_payload,
            drift_payload=drift_payload,
            caveat_payload=caveat_payload,
            point_payload=point_payload,
            absence_payload=absence_payload,
        )
        intake_recovery_payload = build_animal_intake_recovery_review(
            data_root=self.data_root
        )
        sample_database_review_payload = build_animal_sample_database_review(
            data_root=self.data_root,
            report_root=self.report_root,
            point_payload=point_payload,
            review_payload=review_payload,
            intake_recovery_payload=intake_recovery_payload,
        )
        gate_payload = build_animal_publication_release_gate(
            data_root=self.data_root,
            report_root=self.report_root,
            docs_root=self.docs_root,
            point_payload=point_payload,
            review_payload=review_payload,
            sample_database_review_payload=sample_database_review_payload,
            intake_recovery_payload=intake_recovery_payload,
            temporal_comparison_payload={"published_feature_guard_findings": []},
        )

        self.assertEqual(
            review_payload["schema_version"], "animal-foundation-review.v1"
        )
        self.assertFalse(review_payload["reference_grade_claim_allowed"])
        self.assertEqual(
            review_payload["public_posture"],
            "governed_metadata_foundation_not_reference_grade",
        )
        self.assertEqual(
            sample_database_review_payload["schema_version"],
            "animal-sample-database-review.v1",
        )
        self.assertEqual(
            gate_payload["schema_version"], "animal-publication-release-gate.v1"
        )
        self.assertTrue(gate_payload["overall_ok"])
        self.assertFalse(gate_payload["reference_grade_support_ready"])
        self.assertTrue(
            gate_payload["reference_grade_support_requirements"][
                "sample_database_artifacts_present"
            ]
        )

    def test_release_gate_fails_when_docs_overclaim_readiness(self) -> None:
        point_payload = {
            "rows": [
                {
                    "feature_id": "animal-atlas-feature:test",
                    "paper_url": "https://doi.org/10.1/test",
                    "sample_rows": [{"identity": {"stable_token": "x"}}],
                    "site_evidence": {"project_accession": "PRJTEST"},
                    "coordinate_provenance": {"project_accession": "PRJTEST"},
                }
            ]
        }
        review_payload = {
            "reference_grade_claim_allowed": False,
        }
        sample_database_review_payload = {
            "sample_database_claim_supported": True,
            "nordic_view_supported_now": False,
        }
        intake_recovery_payload = {
            "release_guard": {
                "passing": False,
                "implausibly_low_recovery_project_count": 1,
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            docs_root = Path(tmp) / "docs"
            (docs_root / "public" / "nordic-atlas").mkdir(parents=True, exist_ok=True)
            (docs_root / "public" / "pollenomics-data" / "outputs").mkdir(
                parents=True, exist_ok=True
            )
            (docs_root / "index.md").write_text(
                "all-species animal map readiness\nreference-grade nordic animal adna metadata-and-atlas foundation\n",
                encoding="utf-8",
            )
            (docs_root / "public" / "nordic-atlas" / "index.md").write_text(
                "",
                encoding="utf-8",
            )
            (
                docs_root
                / "public"
                / "pollenomics-data"
                / "outputs"
                / "nordic-atlas.md"
            ).write_text(
                "",
                encoding="utf-8",
            )
            gate_payload = build_animal_publication_release_gate(
                data_root=self.data_root,
                report_root=self.report_root,
                docs_root=docs_root,
                point_payload=point_payload,
                review_payload=review_payload,
                sample_database_review_payload=sample_database_review_payload,
                intake_recovery_payload=intake_recovery_payload,
                temporal_comparison_payload={"published_feature_guard_findings": []},
            )

        self.assertFalse(gate_payload["overall_ok"])
        self.assertTrue(any(not row["passed"] for row in gate_payload["checks"]))


@pytest.mark.parametrize("invalid", [True, False, float("nan"), float("inf"), "100"])
def test_admitted_precision_does_not_validate_malformed_age(invalid: object) -> None:
    assert _unsupported_numeric_chronology_exposed(
        {"precision_posture": "sample_precise_point", "time_mean_bp": invalid}
    )


@pytest.mark.parametrize("invalid", [True, float("inf"), "57"])
def test_release_refuses_malformed_published_coordinate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, invalid: object
) -> None:
    from bijux_pollenomics.reporting.adna.foundation_outputs import release

    for name in (
        "build_tracked_animal_atlas_evidence_rows",
        "build_unresolved_site_ledger",
        "build_overbroad_site_ledger",
        "build_project_locality_count_drift",
        "build_project_locality_substitution_ledger",
    ):
        monkeypatch.setattr(release, name, lambda _root: [])
    point = {
        "feature_id": "controlled-point",
        "sample_rows": [{"coordinates": {"latitude": invalid, "longitude": 14}}],
        "site_evidence": {"owner": "source"},
        "coordinate_provenance": {"owner": "source"},
        "paper_url": "https://example.test/citation",
    }

    def result():
        return build_animal_publication_release_gate(
            data_root=tmp_path,
            report_root=tmp_path,
            docs_root=tmp_path,
            point_payload={"rows": [point]},
            review_payload={"reference_grade_claim_allowed": True},
            sample_database_review_payload={
                "sample_database_claim_supported": True,
                "nordic_view_supported_now": True,
            },
            intake_recovery_payload={"release_guard": {"passing": True}},
            temporal_comparison_payload={},
        )

    rejected = result()
    assert not rejected["overall_ok"]
    assert "controlled-point" in str(rejected["checks"])
    point["sample_rows"][0]["coordinates"]["latitude"] = 0
    assert result()["overall_ok"]


def test_reference_grade_context_changes_only_its_publication_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.reporting.adna.foundation_outputs import release
    from bijux_pollenomics.reporting.presentation.report_portal.scientific_accounts import (
        load_routes,
    )

    for name in (
        "build_tracked_animal_atlas_evidence_rows",
        "build_unresolved_site_ledger",
        "build_overbroad_site_ledger",
        "build_project_locality_count_drift",
        "build_project_locality_substitution_ledger",
    ):
        monkeypatch.setattr(release, name, lambda _root: [])

    docs = tmp_path / "docs"
    route_path = "report/animal_atlas_readiness.md"
    reader = docs / route_path
    reader.parent.mkdir(parents=True)
    route = load_routes()[f"docs/{route_path}"]
    assert route.qualification is not None
    approved = [
        f"**{label}.** {text}"
        for label, _, text in route.qualification.reference_grade_contexts
    ]
    assert approved

    def check(text: str) -> dict[str, Any]:
        reader.write_text(text, encoding="utf-8")
        return build_animal_publication_release_gate(
            data_root=tmp_path / "data",
            report_root=tmp_path / "reports",
            docs_root=docs,
            point_payload={"rows": []},
            review_payload={"reference_grade_claim_allowed": False},
            sample_database_review_payload={
                "sample_database_claim_supported": False,
                "nordic_view_supported_now": False,
            },
            intake_recovery_payload={"release_guard": {"passing": True}},
            temporal_comparison_payload={},
        )

    neutral = "Animal evidence has a declared publication scope.\n"
    context = "\n".join(approved) + "\n"
    baseline = check(neutral)
    accepted = check(neutral + context)
    rejected = check(neutral + context + "The atlas is reference-grade.\n")
    variants = [
        check(neutral + context + f"The atlas is reference{separator}grade.\n")
        for separator in ("\u2011", "\u2013", " ")
    ]
    assert baseline["overall_ok"] and accepted["overall_ok"]
    assert not accepted["reference_grade_support_ready"]
    assert not rejected["overall_ok"]
    assert baseline["checks"] == accepted["checks"]
    differences = [
        (before, after)
        for before, after in zip(accepted["checks"], rejected["checks"], strict=True)
        if before != after
    ]
    ((before, after),) = differences
    assert (
        before["check_id"]
        == after["check_id"]
        == "docs_do_not_claim_reference_grade_without_support"
    )
    assert before["passed"] and not after["passed"]
    assert after["findings"] == [f"{route_path}:{len(approved) + 2}"]
    assert all(variant["checks"] == rejected["checks"] for variant in variants)
