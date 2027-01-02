"""Trace retained sample ownership through a controlled fieldwork band."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics.adna.domain.locality import mapping_sample_intervals
from bijux_pollenomics.adna.governance.atlas_candidates.point_inputs import (
    ANIMAL_POINT_PATHS,
    capture_animal_point_inputs,
    use_animal_point_inputs,
)
from bijux_pollenomics.adna.species.definitions import build_species_support_matrix
from bijux_pollenomics.analysis import build_sweden_lake_evidence_richness_report
from bijux_pollenomics.analysis.fieldwork.evidence_richness.temporal import (
    _extract_animal_points,
)
from bijux_pollenomics.reporting.adna.country_outputs.service import (
    build_selected_country_animal_output_bundle,
)

from .test_report.support import _locality, _svar_polygon_feature

pytestmark = pytest.mark.generated_artifacts
RETAINED_POINT_IDENTITY_SHA256 = (
    "83a24601af483def524b9da613adc7e9b187f515248bb5a19072e184926a4293"
)


def test_selected_animal_subset_and_foreign_ownership_reach_band(
    tmp_path: Path,
) -> None:
    """Retained members are counted; a controlled duplicate is refused.

    The lake and human anchor are synthetic. Selected bytes do not by
    themselves qualify their source, reuse rights or scientific admission.
    """
    configured = os.environ.get("BIJUX_TEST_ANIMAL_SOURCE_ROOT")
    if not configured:
        pytest.skip("BIJUX_TEST_ANIMAL_SOURCE_ROOT must identify the retained source")
    root = Path(configured).absolute()
    species_root = root / "adna" / "species"
    if not species_root.is_dir():
        raise ValueError("Declared retained animal source root is not available")
    pins: dict[str, dict[str, str | None] | None] = {}
    for species in build_species_support_matrix():
        if species.latin_name == "Homo sapiens":
            continue
        directory = species_root / species.slug
        pins[species.slug] = (
            None
            if not directory.exists()
            else {
                path: sha256((directory / path).read_bytes()).hexdigest()
                if (directory / path).is_file()
                else None
                for path in ANIMAL_POINT_PATHS
            }
        )
    captured = capture_animal_point_inputs(root, pins)
    identity = json.dumps(
        captured.identity(),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    if sha256(identity).hexdigest() != RETAINED_POINT_IDENTITY_SHA256:
        raise ValueError("Declared animal point source differs from retained witness")
    with use_animal_point_inputs(captured, root):
        bundle, _ = build_selected_country_animal_output_bundle(
            data_root=root,
            country="Sweden",
            version="v66",
            generated_on="2027-01-02",
            inputs=captured,
        )

    def has_dated_subset(row: dict[str, object]) -> bool:
        count = row.get("sample_count")
        return (
            row.get("animal_scope") == "domesticated_core"
            and isinstance(count, int)
            and not isinstance(count, bool)
            and 0 < len(mapping_sample_intervals(row)) < count
        )

    valid = next(row for row in bundle.fieldwork_localities if has_dated_subset(row))
    sample_count = valid["sample_count"]
    sample_ids = valid["sample_ids"]
    assert type(sample_count) is int
    assert isinstance(sample_ids, list) and sample_ids
    points = _extract_animal_points([valid])
    assert sum(point.sample_count for point in points) == sample_count
    assert any(point.time_start_bp is not None for point in points)
    assert any(point.time_start_bp is None for point in points)
    invalid = deepcopy(valid)
    invalid["site_record_id"] = "controlled-invalid-ownership"
    invalid["sample_ids"] = [sample_ids[0]] * 2
    invalid["sample_count"] = 2
    latitude, longitude = valid["latitude"], valid["longitude"]
    assert isinstance(latitude, (int, float)) and not isinstance(latitude, bool)
    assert isinstance(longitude, (int, float)) and not isinstance(longitude, bool)
    latitude, longitude = float(latitude), float(longitude)
    registry = tmp_path / "svar" / "normalized" / "sweden_lake_registry.geojson"
    registry.parent.mkdir(parents=True)
    registry.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    _svar_polygon_feature(
                        record_id="1001",
                        name="Controlled lake",
                        latitude=latitude,
                        longitude=longitude,
                        area_km2=1.0,
                    )
                ],
            }
        ),
        encoding="utf-8",
    )
    report = build_sweden_lake_evidence_richness_report(
        context_root=tmp_path,
        human_localities=(
            _locality("Controlled human", latitude, longitude, sample_count=1),
        ),
        animal_localities=(valid, invalid),
        radii_km=(10,),
    )
    assert report.methodology["candidate_source"] == "svar_lake_registry"
    assert report.candidate_count == 1
    assert (
        report.assessments[0].band_scores[0].domesticated_animal_sample_count
        == sample_count
    )
    refusals = report.methodology["animal_sample_ownership_refusals"]
    assert isinstance(refusals, list)
    assert len(refusals) == 1
    assert isinstance(refusals[0], dict)
    assert refusals[0]["source_record"] == "controlled-invalid-ownership"
    assert refusals[0]["reason"] == "invalid_sample_ownership"
    assert capture_animal_point_inputs(root, pins).identity() == captured.identity()
