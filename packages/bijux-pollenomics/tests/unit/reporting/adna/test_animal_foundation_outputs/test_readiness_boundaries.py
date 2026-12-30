"""Exercise public readiness against exact coverage and release blockers."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from bijux_pollenomics.reporting.adna.foundation_outputs import recovery


@pytest.fixture
def readiness(monkeypatch):
    values = {
        "build_project_registry": [{}],
        "build_paper_registry": [
            SimpleNamespace(
                supplementary_count=1, supplementary_download_status="archived"
            )
        ]
        * 5,
        "build_supplement_registry": [{}],
        "_load_all_site_evidence_rows": [{}],
        "_load_all_project_sample_chronology_rows": [
            {"chronology_normalization_status": "normalized_point"}
        ]
        * 100,
        "_load_all_coordinate_rows": [{}],
        "_load_all_project_sample_site_rows": [{}],
        "build_sample_locality_conflict_ledger": [],
        "build_sample_locality_manual_curation_workflow_rows": [],
        "build_project_locality_substitution_ledger": [],
        "build_site_name_normalization_dictionary_rows": [],
        "build_project_locality_completeness_rows": [],
        "_load_country_payloads": [{"country": "Sweden"}],
    }
    for name, value in values.items():
        monkeypatch.setattr(recovery, name, lambda *_args, value=value: value)

    def build(total, mapped, *, guard=True, blockers=()):
        monkeypatch.setattr(recovery, "_load_all_sample_rows", lambda *_: [{}] * total)
        points = [
            {"sample_record_ids": [f"sample-{i}" for i in range(j, mapped, 25)]}
            for j in range(25)
        ]
        return recovery.build_animal_sample_database_review(
            data_root=Path("unused"),
            report_root=Path("unused"),
            point_payload={"row_count": 25, "rows": points},
            review_payload={"blockers": list(blockers)},
            intake_recovery_payload={
                "release_guard": {
                    "passing": guard,
                    "implausibly_low_recovery_project_count": int(not guard),
                },
                "stage_review": {
                    "blocked_projects": int(not guard),
                    "ready_for_publication_review": int(guard),
                },
            },
        )

    return build


def test_readiness_uses_exact_coverage_and_applicable_blockers(readiness):
    for total, mapped, nordic, regional in (
        (2001, 100, False, False),
        (2000, 100, True, False),
        (1999, 100, True, False),
        (10001, 2000, True, False),
        (10000, 2000, True, True),
        (9999, 2000, True, True),
        (0, 0, False, False),
    ):
        result = readiness(total, mapped)
        assert result["nordic_view_supported_now"] is nordic
        assert result["region_agnostic_contract_ready"] is regional
        assert ("mapped_sample_share_still_too_low" in result["posture_findings"]) is (
            not nordic
        )
    assert readiness(2001, 100)["counts"]["mapped_sample_share"] == 0.05
    assert readiness(10001, 2000)["counts"]["mapped_sample_share"] == 0.2

    failed = readiness(100, 25, guard=False)
    assert failed["nordic_view_supported_now"] is True
    assert failed["region_agnostic_contract_ready"] is False
    assert "project_recovery_release_guard_still_failing" in failed["blockers"]
    assert "project_recovery_release_guard_still_failing" in failed["posture_findings"]
    assert readiness(100, 25)["region_agnostic_contract_ready"] is True
    assert (
        readiness(100, 25, blockers=("review_blocker",))[
            "region_agnostic_contract_ready"
        ]
        is False
    )


@pytest.mark.parametrize("state", ["missing", "mismatched", "unreadable", "valid"])
def test_report_counts_only_usable_supplements(readiness, monkeypatch, tmp_path, state):
    import json

    from bijux_pollenomics.adna.sources.library import (
        build_paper_registry,
        invalidate_source_library_caches,
    )
    from bijux_pollenomics.adna.workflow.source_artifacts import (
        refresh_source_artifact_receipt,
        write_source_artifact_bytes,
    )

    output_root = tmp_path / "data"
    logical = (
        output_root
        / "adna/governance/source_library/papers/10.1038-s41562-021-01083-y/supplementary/custom.pdf"
    )
    logical.parent.mkdir(parents=True)
    receipt = logical.with_suffix(".pdf.metadata.json")
    receipt.write_text(
        json.dumps(
            {
                "paper_doi": "10.1038/s41562-021-01083-y",
                "artifact_kind": "supplementary_pdf",
            }
        )
    )
    if state == "unreadable":
        logical.with_name(logical.name + ".gz").write_bytes(b"not-gzip")
    elif state != "missing":
        write_source_artifact_bytes(logical, b"pdf bytes")
        refresh_source_artifact_receipt(logical, output_root=output_root)
        if state == "mismatched":
            payload = json.loads(receipt.read_text())
            payload["content_sha256"] = "0" * 64
            receipt.write_text(json.dumps(payload))
    invalidate_source_library_caches()
    paper = next(
        row
        for row in build_paper_registry(output_root)
        if row.paper_doi == "10.1038/s41562-021-01083-y"
    )
    assert paper.supplementary_count > 0
    monkeypatch.setattr(recovery, "build_paper_registry", lambda *_: [paper])
    report = readiness(100, 25)
    assert report["counts"]["papers_with_archived_supplements"] == int(state == "valid")
