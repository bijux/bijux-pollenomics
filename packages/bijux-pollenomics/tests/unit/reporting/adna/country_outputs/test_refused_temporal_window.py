"""Country and aDNA output keep refused source dates out of window grouping."""

from dataclasses import replace
from pathlib import Path

import pytest

from bijux_pollenomics.adna.domain.models.chronology import AdnaChronology
from bijux_pollenomics.core.repository import repository_data_root
from bijux_pollenomics.reporting.adna.animal_localities.features import (
    _build_point_feature,
)
from bijux_pollenomics.reporting.adna.atlas_evidence_rows import (
    build_tracked_animal_atlas_evidence_rows,
)
from bijux_pollenomics.reporting.adna.country_outputs import service
from bijux_pollenomics.reporting.adna.country_outputs.projection.assignment import (
    assign_evidence_row_to_country,
)


def test_country_and_point_outputs_do_not_admit_refused_source_bounds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data_root = repository_data_root(__file__)
    rows = build_tracked_animal_atlas_evidence_rows(data_root)
    original = next(
        row
        for row in rows
        if assign_evidence_row_to_country(row, "Sweden") is not None
    )
    chronology = AdnaChronology(
        "controlled source 1200-2000 BP",
        1200,
        2000,
        1600,
        evidence_class="direct_radiocarbon_date",
        precision_posture="sample_precise_interval",
        refusal_reason_code="conflicting_temporal_bounds",
    )
    row = replace(original, chronology=chronology)
    monkeypatch.setattr(
        service, "build_tracked_animal_atlas_evidence_rows", lambda _: (row,)
    )
    bundle = service.build_country_animal_output_bundle(
        data_root=Path(data_root),
        country="Sweden",
        version="controlled",
        generated_on="1970-01-01",
    )
    country = bundle.localities[0]
    point = _build_point_feature(row=row, dataset_review={}, review_lookup={})
    for output in (country, point):
        assert output["temporal_window_key"] == "unresolved"
        assert output["time_start_bp"] is None and output["time_end_bp"] is None
        semantics = output["temporal_semantics"]
        assert isinstance(semantics, dict)
        assert semantics["noncomparable_source_bounds"]["time_start_bp"] == 1200
        assert output["time_label"] == "controlled source 1200-2000 BP"
