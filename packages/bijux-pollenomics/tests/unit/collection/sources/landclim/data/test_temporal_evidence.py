from __future__ import annotations

from dataclasses import replace
from typing import cast
import unittest

from bijux_pollenomics.collection.contracts.models import ContextPointRecord
from bijux_pollenomics.collection.sources.landclim import (
    build_landclim_spatiotemporal_review,
)
from bijux_pollenomics.collection.sources.landclim.time_windows import (
    _require_uncertainty_pair,
)


class LandClimTemporalEvidenceTests(unittest.TestCase):
    def test_model_estimates_require_exact_non_negative_uncertainty(self) -> None:
        with self.assertRaisesRegex(ValueError, "missing=\\['Picea'\\]"):
            _require_uncertainty_pair(
                {"Picea": 0.2},
                {},
                dataset_id="900966",
                record_id="GC1:0-100 BP",
            )
        with self.assertRaisesRegex(ValueError, "standard_errors=\\['Picea'\\]"):
            _require_uncertainty_pair(
                {"Picea": 0.2},
                {"Picea": -0.01},
                dataset_id="900966",
                record_id="GC1:0-100 BP",
            )

    def test_spatiotemporal_review_links_windows_and_bibliography_by_dataset(
        self,
    ) -> None:
        record = ContextPointRecord(
            source="LandClim",
            layer_key="landclim-pollen-sites",
            layer_label="LandClim pollen site sequences",
            category="Pollen sequence",
            country="Sweden",
            record_id="937075:lake-one",
            name="Lake One",
            latitude=59.5,
            longitude=17.5,
            geometry_type="Point",
            subtitle="Site sequence",
            description="One governed sequence",
            source_url="https://doi.org/10.1594/PANGAEA.937075",
            record_count=1,
            popup_rows=(),
            time_start_bp=0,
            time_end_bp=100,
            time_mean_bp=50,
            time_label="0-100 BP",
            temporal_semantics={"comparability_posture": "numeric_interval"},
        )
        temporal_grid: dict[str, object] = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": None,
                    "properties": {
                        "dataset_id": "937075",
                        "parent_grid_record_id": "GC001",
                        "time_start_bp": 0,
                        "time_end_bp": 100,
                        "time_label": "0-100 BP",
                        "bibliography_reference_keys": [
                            "githumbi-et-al-2022",
                            "sugita-2007-reveals",
                        ],
                    },
                }
            ],
        }
        bibliography: dict[str, object] = {
            "reference_count": 2,
            "datasets": [
                {
                    "dataset_id": "937075",
                    "label": "LandClim II",
                    "doi": "https://doi.org/10.1594/PANGAEA.937075",
                    "citation": "Fyfe et al. (2021)",
                    "related_reference_keys": [
                        "githumbi-et-al-2022",
                        "sugita-2007-reveals",
                    ],
                }
            ],
        }

        review = build_landclim_spatiotemporal_review(
            [record], temporal_grid, bibliography
        )

        self.assertEqual(review["numeric_site_interval_count"], 1)
        self.assertEqual(review["numeric_temporal_grid_feature_count"], 1)
        self.assertTrue(review["all_temporal_grid_rows_have_bibliography_links"])
        rows = cast(list[dict[str, object]], review["rows"])
        self.assertEqual(rows[0]["temporal_window_count"], 1)
        self.assertEqual(rows[0]["temporal_grid_cell_count"], 1)
        self.assertTrue(rows[0]["bibliography_linkage_complete"])
        self.assertEqual(
            rows[0]["temporal_posture"], "site_intervals_and_modeled_grid_windows"
        )
        unresolved = replace(
            record, time_start_bp=None, time_end_bp=None, time_mean_bp=None
        )
        contextual = build_landclim_spatiotemporal_review(
            [unresolved], temporal_grid, bibliography
        )
        contextual_row = cast(list[dict[str, object]], contextual["rows"])[0]
        self.assertEqual(contextual_row["numeric_site_interval_count"], 0)
        self.assertEqual(
            contextual_row["temporal_posture"],
            "contextual_sites_and_modeled_grid_windows",
        )


def test_marquer_site_metadata_does_not_imply_sequence_chronology(
    monkeypatch, tmp_path
) -> None:
    from dataclasses import asdict

    from bijux_pollenomics.collection.sources.landclim import sites
    from bijux_pollenomics.reporting.map_document.temporal_admission import (
        feature_occurrence_intervals,
        feature_temporal_admission,
    )
    from tests.support.workbooks import write_xlsx

    rows = [
        [
            "",
            "Site Name",
            "Source",
            "Lat.",
            "Long.",
            "Elevation",
            "Area",
            "Basin",
            "Age/depth model",
            "Ages for age/depth model",
        ],
        ["GC-18"],
        [
            "",
            "Krageholmssjön",
            "EPD",
            "55.30.00N",
            "13.44.00E",
            "43",
            "220",
            "Lake",
            "Authors/published",
            "4",
        ],
    ]
    source = tmp_path / "source.xlsx"
    write_xlsx(source, {"Metadata": rows})
    monkeypatch.setattr(sites, "classify_country", lambda *_args: "Sweden")
    [record] = sites.marquer_site_records(source, (10, 50, 20, 60), {})

    assert record.record_id == "900966:GC18:Krageholmssjön"
    assert record.record_count == 1
    assert (record.time_start_bp, record.time_end_bp, record.time_mean_bp) == (
        None,
        None,
        None,
    )
    assert record.time_label == ""
    assert record.temporal_semantics["comparability_posture"] == "unresolved"
    assert (
        record.temporal_semantics["evidence_class"] == "pollen_site_sequence_coverage"
    )
    assert ("Sequence chronology", "Not reported in site metadata") in record.popup_rows
    assert ("Age/depth model", "Authors/published") in record.popup_rows
    assert ("Ages for age/depth model", "4") in record.popup_rows
    assert ("Record count scope", "One site metadata row") in record.popup_rows
    assert not any(label == "Time windows" for label, _ in record.popup_rows)
    assert feature_temporal_admission(asdict(record)) == ("contextual", None)
    assert feature_occurrence_intervals(asdict(record)) == ()


if __name__ == "__main__":
    unittest.main()
