"""Generated country-output chronology integration checks."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from bijux_pollenomics.core.repository import repository_data_root
from bijux_pollenomics.reporting.adna.country_outputs.projection.samples import (
    load_country_sample_lookup,
)
from bijux_pollenomics.reporting.adna.country_outputs.service import (
    build_country_animal_output_bundle,
)
from bijux_pollenomics.adna.domain.locality import mapping_sample_intervals

pytestmark = pytest.mark.generated_artifacts


def test_fieldwork_context_retains_owned_sample_chronology() -> None:
    bundle = build_country_animal_output_bundle(
        data_root=Path(os.environ["BIJUX_TEST_DATA_ROOT"])
        if "BIJUX_TEST_DATA_ROOT" in os.environ
        else repository_data_root(__file__),
        country="Sweden",
        version="test",
        generated_on="1970-01-01",
    )
    source = next(row for row in bundle.localities if row["locality"] == "Nevishög")
    context = next(
        row for row in bundle.fieldwork_localities if row["locality"] == "Nevishög"
    )
    assert "sample_chronologies" not in source
    public_localities = bundle.as_dict()["localities"]
    assert isinstance(public_localities, list)
    assert all("sample_chronologies" not in row for row in public_localities)
    supports = mapping_sample_intervals(context)
    assert len(supports) == 1
    assert (supports[0][1].younger_bp, supports[0][1].older_bp) == (9133, 9536)
    assert not supports[0][0].provenance_path
    assert not supports[0][0].provenance_locator
    assert not supports[0][0].provenance_excerpt


def test_denmark_retains_aurochs_sample_chronology_as_wild_context() -> None:
    bundle = build_country_animal_output_bundle(
        data_root=repository_data_root(__file__),
        country="Denmark",
        version="test",
        generated_on="1970-01-01",
    )
    lundby = next(
        row
        for row in bundle.localities
        if row["locality"] == "Lundby I"
        and row["animal_scope"] == "wild_or_progenitor_context"
    )

    assert (lundby["time_start_bp"], lundby["time_end_bp"]) == (None, None)
    assert lundby["chronology_precision_posture"] == "display_coverage_only"
    assert lundby["temporal_comparability_posture"] == "contextual_label_only"
    assert lundby["coordinate_confidence"] == "approximate"

    sample_ids = lundby["sample_record_ids"]
    assert isinstance(sample_ids, list)
    sample_rows = {
        str(row["sample_record_id"]): row
        for row in bundle.sample_rows
        if row["sample_record_id"] in sample_ids
    }
    assert len(sample_rows) == 2
    assert {row["time_label"] for row in sample_rows.values()} == {
        "6754-7744 BP",
        "6748-7744 BP",
    }
    assert all(
        row["animal_scope"] == "wild_or_progenitor_context"
        and row["chronology_precision_posture"] == "sample_approximate_or_modeled"
        and row["chronology_normalization_status"] == "normalized_interval"
        and row["chronology_provenance_locator"]
        for row in sample_rows.values()
    )
    lookup = load_country_sample_lookup(repository_data_root(__file__))
    intervals = set()
    for sample_id in sample_rows:
        chronology = lookup[sample_id].get("chronology")
        assert isinstance(chronology, dict)
        intervals.add((chronology.get("time_start_bp"), chronology.get("time_end_bp")))
    assert intervals == {(6754, 7744), (6748, 7744)}

    progenitor = next(
        row
        for row in bundle.species_rows
        if row["species_latin_name"] == "Bos taurus"
        and row["animal_scope"] == "wild_or_progenitor_context"
    )
    assert progenitor["oldest_signal_bp"] is None
    assert progenitor["youngest_signal_bp"] is None
    domesticated = [
        row
        for row in bundle.species_rows
        if row["species_latin_name"] == "Bos taurus"
        and row["animal_scope"] == "domesticated_core"
    ]
    assert domesticated == []
