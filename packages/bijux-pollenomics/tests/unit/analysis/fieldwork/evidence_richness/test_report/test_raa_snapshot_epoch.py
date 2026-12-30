"""Fieldwork reports use one admitted RAÄ density generation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bijux_pollenomics.analysis import build_sweden_lake_evidence_richness_report
from bijux_pollenomics.analysis.fieldwork.evidence_richness.service import context
from bijux_pollenomics.collection.sources.raa import assess_raa_density_authority
from bijux_pollenomics.collection.sources.raa.authority import (
    RaaAuthoritySnapshot,
    capture_raa_authority_snapshot,
)

from .support import _admit_raa_density_fixture, _point_feature, _write_json


def test_report_retains_admitted_density_after_source_replacement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file refresh cannot mix authority counts and fieldwork band counts."""
    root = tmp_path / "inputs"
    _write_json(
        root / "neotoma/normalized/nordic_pollen_sites.geojson",
        {
            "type": "FeatureCollection",
            "features": [
                _point_feature(
                    source="Neotoma",
                    layer_key="neotoma-pollen",
                    layer_label="Neotoma pollen sites",
                    category="Pollen",
                    country="Sweden",
                    record_id="n1",
                    name="Lake Alpha",
                    latitude=57.0,
                    longitude=14.0,
                    description="Lake basin with pollen sequence.",
                )
            ],
        },
    )
    _admit_raa_density_fixture(root, heritage_site_count=15)
    path = root / "raa/normalized/sweden_archaeology_density.geojson"
    assert assess_raa_density_authority(root).admitted
    baseline = build_sweden_lake_evidence_richness_report(
        context_root=root, human_localities=(), animal_localities=()
    )
    assert baseline.candidate_count == 1
    assert baseline.assessments[0].band_scores[0].raa_density_site_count == 12
    captured: list[RaaAuthoritySnapshot] = []

    def capture_then_replace(input_root: Path) -> RaaAuthoritySnapshot:
        snapshot = capture_raa_authority_snapshot(input_root)
        assert snapshot.decision.admitted
        density = json.loads(path.read_bytes())
        density["features"][0]["properties"]["count"] = 999
        path.write_text(json.dumps(density), encoding="utf-8")
        captured.append(snapshot)
        return snapshot

    monkeypatch.setattr(context, "capture_raa_authority_snapshot", capture_then_replace)
    raced = build_sweden_lake_evidence_richness_report(
        context_root=root, human_localities=(), animal_localities=()
    )
    assert len(captured) == 1
    assert raced.as_dict() == baseline.as_dict()
    assert raced.assessments[0].band_scores[0].raa_density_site_count == 12
    assert not assess_raa_density_authority(root).admitted
