"""Reader snapshot claims follow the retained Neotoma and SEAD reviews."""

from collections import Counter
import json
from pathlib import Path


def test_public_snapshot_posture_matches_retained_temporal_evidence() -> None:
    root = Path(__file__).resolve().parents[7]
    neotoma = json.loads(
        (root / "data/neotoma/review/temporal_review.json").read_bytes()
    )
    assert neotoma["source_site_denominator"] == 200
    assert neotoma["governed_country_projected_site_count"] == 193
    assert neotoma["excluded_site_count"] == 7
    assert neotoma["comparability_posture_counts"] == {
        "contextual_label_only": 169,
        "unresolved": 24,
    }
    assert neotoma["coverage_summary"]["compact_numeric_site_interval_count"] == 0
    for path in (
        "data/neotoma/normalized/nordic_pollen_sites.geojson",
        "docs/report/regions/nordic/nordic_pollen_sites.geojson",
    ):
        features = json.loads((root / path).read_bytes())["features"]
        assert len(features) == 193
        assert (
            Counter(
                f["properties"]["temporal_semantics"]["comparability_posture"]
                for f in features
            )
            == neotoma["comparability_posture_counts"]
        )
        assert all(
            f["properties"][key] is None
            for f in features
            for key in ("time_start_bp", "time_end_bp", "time_mean_bp")
        )
    sead = json.loads((root / "data/sead/review/temporal_review.json").read_bytes())[
        "inventory_summary"
    ]
    manifest = json.loads(
        (
            root
            / "data/sead/normalized/acquisitions/sead-full-evidence-39bfff6a-ce80714e/evidence_materialization_manifest.json"
        ).read_bytes()
    )
    assert sead["temporal_capture_posture"] == "linked_chronology_captured"
    assert sead["dating_range_row_count"] == 7377
    assert (
        sead["chronology_record_count"] == manifest["chronology_claim_count"] == 25109
    )
    capabilities = (
        root / "docs/public/pollenomics/foundation/evidence-engine-capabilities.md"
    ).read_text()
    bullet = capabilities.split("- the Neotoma review covers", 1)[1].split("\n- ", 1)[0]
    bullet = " ".join(bullet.split())
    assert f"{neotoma['source_site_denominator']} source sites" in bullet
    assert f"{neotoma['governed_country_projected_site_count']} are projected" in bullet
    assert (
        f"{neotoma['excluded_site_count']} are excluded pending country review"
        in bullet
    )
    assert (
        f"{neotoma['comparability_posture_counts']['contextual_label_only']} contextual-only"
        in bullet
    )
    assert (
        f"{neotoma['comparability_posture_counts']['unresolved']} unresolved" in bullet
    )
    assert "zero numeric site intervals" in bullet
    assert "170 numerically comparable site spans" not in capabilities
    limits = (
        root / "docs/public/pollenomics/quality/runtime-invariants-and-limits.md"
    ).read_text()
    neotoma_row = next(
        line for line in limits.splitlines() if line.startswith("| the current Neotoma")
    )
    assert "Neotoma compact point layer has no numeric site intervals" in neotoma_row
    assert (
        f"{neotoma['comparability_posture_counts']['contextual_label_only']} contextual"
        in neotoma_row
    )
    assert (
        f"{neotoma['comparability_posture_counts']['unresolved']} unresolved"
        in neotoma_row
    )
    assert "do not support site-level time filtering" in neotoma_row
    sead_row = next(
        line for line in limits.splitlines() if line.startswith("| the current SEAD")
    )
    assert f"{sead['dating_range_row_count']:,} linked dating-range rows" in sead_row
    assert "claim-level comparability remains a separate decision" in sead_row
    assert "the current SEAD materialization has no linked dating rows" not in limits


def test_test_strategy_names_the_projected_neotoma_denominator() -> None:
    root = Path(__file__).resolve().parents[7]
    review = json.loads(
        (root / "data/neotoma/review/temporal_review.json").read_bytes()
    )
    assert review["governed_country_projected_site_count"] == 193
    page = (root / "docs/public/pollenomics/quality/test-strategy.md").read_text()
    assert "193 projected Neotoma site points provide pollen context" in page
    assert "200 Neotoma sites provide pollen context" not in page
