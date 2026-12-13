"""A dated locality cannot contribute more people than its owned population."""

from dataclasses import replace
import json
from pathlib import Path
import runpy

import pytest

from bijux_pollenomics.adna.domain.models import AdnaLocalitySummary
from bijux_pollenomics.analysis import build_sweden_lake_evidence_richness_report
from bijux_pollenomics.analysis.fieldwork.evidence_richness.models import (
    LakeEvidenceRichnessReport,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness.temporal import (
    _extract_human_points,
)

_locality = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "ranking_examples.py")
)["_locality"]


def test_human_locality_sample_accounting_in_public_report(tmp_path: Path) -> None:
    path = tmp_path / "neotoma/normalized/nordic_pollen_sites.geojson"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [18.0, 59.0]},
                        "properties": {
                            "country": "Sweden",
                            "name": "Lake One",
                            "description": "Lake basin",
                            "layer_key": "neotoma-pollen",
                            "record_id": "lake-1",
                        },
                    }
                ],
            }
        )
    )
    valid = _locality("Lake One", 59.0, 18.0, sample_count=2)

    def report(locality: AdnaLocalitySummary) -> LakeEvidenceRichnessReport:
        return build_sweden_lake_evidence_richness_report(
            context_root=tmp_path, human_localities=[locality], animal_localities=[]
        )

    good = report(valid)
    assert len(good.assessments) == 1
    assert good.assessments[0].band_scores[0].human_adna_sample_count == 2
    # One undated member retains its count but never acquires an interval.
    partial = replace(valid, sample_chronologies=valid.sample_chronologies[:1])
    assert report(partial).assessments[0].band_scores[0].human_adna_sample_count == 2
    dated, unresolved = _extract_human_points([partial])
    assert dated.time_start_bp == 2500 and dated.time_end_bp == 3500
    assert unresolved.time_start_bp is None and unresolved.time_end_bp is None
    assert unresolved.sample_count == 1

    variants = (
        replace(valid, sample_count=1),
        replace(valid, sample_ids=("S0", "S0")),
        replace(valid, sample_ids=("S0", "")),
        replace(
            valid,
            sample_chronologies=(
                valid.sample_chronologies[0],
                valid.sample_chronologies[0],
            ),
        ),
        replace(
            valid,
            sample_chronologies=(
                replace(valid.sample_chronologies[0], sample_id="foreign"),
            ),
        ),
    )
    for invalid in variants:
        with pytest.raises(ValueError, match="Human locality"):
            report(invalid)
