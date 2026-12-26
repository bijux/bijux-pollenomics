"""Private recovery products preserve nulls, evidence limits and source custody."""

import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from typing import cast
from xml.etree import ElementTree as ET

import pytest

from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics_dev.source_completion.swedish_age_recovery import publication
from bijux_pollenomics_dev.source_completion.swedish_age_recovery.publication import (
    build_products,
    publish,
)
from bijux_pollenomics_dev.source_completion.swedish_age_recovery.register import (
    RegisterBinding,
)
from bijux_pollenomics_dev.source_completion.swedish_age_recovery.review import (
    ChronologyRecoveryReview,
)
from bijux_pollenomics_dev.source_completion.swedish_age_recovery.source import (
    CapturedRecoveryReview,
)


class Evidence:
    unchanged = True

    def assert_unchanged(self) -> None:
        if not self.unchanged:
            raise ValueError("source changed")

    def input_records(self) -> list[dict[str, str]]:
        return [{"authority": "raw", "path": "manifest.json", "sha256": "source"}]


def fixture(
    screen_sha: str, register_sha: str
) -> tuple[CapturedRecoveryReview, RegisterBinding, Evidence]:
    sample = {
        "sample_id": "sample",
        "site_id": "site",
        "collection_unit_id": "unit",
        "dataset_id": "dataset",
        "source_depth": 0,
        "depth_unit": "not_asserted",
        "age_route": "no_typed_or_numeric_age",
        "native_age_field_status": "records_present",
        "native_age_occurrences": 1,
        "normalized_age_occurrences": 1,
        "typed_or_numeric_age_occurrences": 0,
        "null_valued_age_occurrences": 1,
        "native_age_correspondence": "verified_no_occurrence_loss",
        "age_claim_ids": ["claim"],
        "age_refusal_reasons": [],
        "screen_refusal_reasons": ["no_sample_owned_comparable_typed_age"],
        "count_candidate_observations": 1,
    }
    site = {
        "site_id": "site",
        "screen_total": 2,
        "screen_candidates": 1,
        "screen_refused": 1,
        "site_loss": "partial",
        "multiple_comparable_claim_samples": 0,
    }
    unit = {
        "site_id": "site",
        "collection_unit_id": "unit",
        "sample_count": 2,
        "sample_depth_present": 1,
        "native_age_omitted_samples": 0,
        "native_age_null_samples": 0,
        "native_age_empty_array_samples": 1,
        "native_age_records_present_samples": 1,
        "native_age_occurrences": 1,
        "normalized_age_occurrences": 1,
        "typed_or_numeric_age_occurrences": 0,
        "null_valued_age_occurrences": 1,
        "native_age_correspondence": "verified_no_occurrence_loss",
        "chronology_rows": 1,
        "identified_chronology_rows": 0,
        "control_rows": 1,
        "controls_with_age_and_depth_fields": 0,
        "control_conflicts": 0,
        "orphan_chronology_rows": 1,
        "orphan_control_rows": 1,
        "orphan_reason_counts": {"chronology:missing_source_identifier": 1},
        "depth_age_mapping_status": "not_established",
    }
    summary = {
        "samples_with_comparable_source_age": 2,
        "samples_without_comparable_source_age": 0,
        "sites_with_comparable_source_age": 1,
        "sites_without_comparable_source_age": 0,
        "samples_before_screen": 2,
        "sites_before_screen": 1,
        "samples_screen_candidates": 1,
        "samples_screen_refused": 1,
        "site_loss_counts": {"partial": 1},
    }
    review = ChronologyRecoveryReview((sample,), (site,), summary)
    evidence = Evidence()
    captured = CapturedRecoveryReview(
        review,
        (unit,),
        (),
        (),
        {"site": "A & B"},
        ({"chronology_claim_id": "claim", "source_age_value": None},),
        (),
        (
            {
                "source_observation": {
                    "sample_id": "sample",
                    "source_value": 0,
                    "source_unit": "NISP",
                },
                "count_status": "count_candidate",
                "typed_count": 0,
            },
        ),
        "snapshot",
        "raw",
        "normalized",
        screen_sha,
        "legacy_unverified",
        0,
        cast(NeotomaEvidence, evidence),
    )
    binding = RegisterBinding(
        register_sha, 3, 2, 1, "a" * 64, "b" * 64, "c" * 64, "2026-01-01T00:00:00Z"
    )
    return captured, binding, evidence


def test_products_preserve_nulls_zero_counts_and_conditional_scope() -> None:
    captured, binding, _ = fixture("screen", "register")
    products = build_products(captured, binding)
    (row,) = list(csv.DictReader(io.StringIO(products["age-recovery.csv"].decode())))
    assert row["site_name"] == "A & B" and row["source_depth"] == "0"
    assert row["native_age_field_status"] == "records_present"
    assert row["null_valued_age_occurrences"] == "1"
    (unit_row,) = list(
        csv.DictReader(io.StringIO(products["site-chronology.csv"].decode()))
    )
    assert unit_row["native_age_empty_array_samples"] == "1"
    assert (
        unit_row["native_age_occurrences"]
        == unit_row["normalized_age_occurrences"]
        == "1"
    )
    assert json.loads(products["age-claims.jsonl"])["source_age_value"] is None
    assert json.loads(products["depth-count-observations.jsonl"])["typed_count"] == 0
    svg = products["sample-waterfall.svg"].decode()
    assert "A &amp; B" in svg and "not BP zero" in svg and "unit not asserted" in svg
    assert "Age-only source comparability: 2 samples across 1 sites" in svg
    assert "Comparable source ages are not selected chronologies" in svg
    plotted = {
        row.attrib["data-role"]: int(row.attrib["data-source-samples"])
        for row in ET.fromstring(svg).findall(".//{http://www.w3.org/2000/svg}rect")
        if "data-role" in row.attrib
    }
    assert plotted == {
        "before": 2,
        "complete-site-loss": 0,
        "partial-site-loss": 1,
        "after": 1,
    }
    page = products["evidence-priorities.html"].decode()
    assert "3 samples" in page and "1 other registered samples" in page
    assert "Age-only source comparability: 2 samples across 1 sites" in page
    assert "not independent basins" in page and "no budget ranking" in page
    assert "Supported source-count lead: A &amp; B, sample; value 0 NISP" in page
    assert "Unavailable age: A &amp; B, sample" in page
    blockers = list(csv.DictReader(io.StringIO(products["blockers.csv"].decode())))
    assert all(
        row["recovered_samples"] == "" and row["independent_basins"] == ""
        for row in blockers
    )
    ranked = [row for row in blockers if row["screen_priority_rank"]]
    assert len(ranked) == 1
    assert all(row["dependency_id"] in page for row in blockers)
    assert ranked[0]["conditional_screen_samples_upper_bound"] == "1"
    assert ranked[0]["conditional_new_screen_sites_upper_bound"] == "0"
    assert "not feasible or achieved gains" in page


def test_waterfall_refuses_inconsistent_site_and_sample_denominators() -> None:
    captured, binding, _ = fixture("screen", "register")
    captured.review.summary["samples_screen_refused"] = 2
    with pytest.raises(ValueError, match="counts do not reconcile"):
        build_products(captured, binding)


def test_private_publication_rechecks_inputs_and_refuses_replacement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    screen = tmp_path / "screen"
    screen.write_bytes(b"screen")
    register = tmp_path / "register"
    register.write_bytes(b"register")
    captured, binding, evidence = fixture(
        sha256(b"screen").hexdigest(), sha256(b"register").hexdigest()
    )
    monkeypatch.setattr(
        "bijux_pollenomics_dev.source_completion.swedish_age_recovery.publication.subprocess.check_output",
        lambda *_args, **_kwargs: "abc123\n",
    )
    output = artifacts / "review"
    publish(tmp_path, output, captured, binding, screen, register, ["command"])
    assert output.stat().st_mode & 0o077 == 0
    assert all(path.stat().st_mode & 0o077 == 0 for path in output.iterdir())
    manifest = json.loads((output / "manifest.json").read_bytes())
    assert manifest["owner_evidence_status"] == "legacy_unverified"
    assert manifest["scientific_admission"] == "not established"
    for name, digest in manifest["product_sha256"].items():
        assert sha256((output / name).read_bytes()).hexdigest() == digest
    with pytest.raises(ValueError, match="new ordinary directory"):
        publish(tmp_path, output, captured, binding, screen, register, ["command"])
    screen.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Screen changed"):
        publish(
            tmp_path,
            artifacts / "changed",
            captured,
            binding,
            screen,
            register,
            ["command"],
        )
    assert not (artifacts / "changed").exists()
    screen.write_bytes(b"screen")
    evidence.unchanged = False
    with pytest.raises(ValueError, match="source changed"):
        publish(
            tmp_path,
            artifacts / "stale",
            captured,
            binding,
            screen,
            register,
            ["command"],
        )
    assert not (artifacts / "stale").exists()


def test_csv_rejects_formula_text_without_rewriting_source_names() -> None:
    captured, binding, _ = fixture("screen", "register")
    captured.site_names["site"] = "=malicious"
    with pytest.raises(ValueError, match="unsafe"):
        build_products(captured, binding)


def test_parent_replacement_cannot_redirect_private_source_peers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    parent = tmp_path / "artifacts"
    parent.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    screen, register = tmp_path / "screen", tmp_path / "register"
    screen.write_bytes(b"screen")
    register.write_bytes(b"register")
    captured, binding, _ = fixture(
        sha256(b"screen").hexdigest(), sha256(b"register").hexdigest()
    )
    original = publication.build_products

    def replace_parent(
        source: CapturedRecoveryReview, roster: RegisterBinding
    ) -> dict[str, bytes]:
        peers = original(source, roster)
        parent.rename(tmp_path / "original-artifacts")
        parent.symlink_to(outside, target_is_directory=True)
        return peers

    monkeypatch.setattr(publication, "build_products", replace_parent)
    monkeypatch.setattr(
        "bijux_pollenomics_dev.source_completion.swedish_age_recovery.publication.subprocess.check_output",
        lambda *_args, **_kwargs: "abc123\n",
    )
    with pytest.raises((OSError, ValueError)):
        publish(tmp_path, parent / "review", captured, binding, screen, register, [])
    assert not list(outside.iterdir())
