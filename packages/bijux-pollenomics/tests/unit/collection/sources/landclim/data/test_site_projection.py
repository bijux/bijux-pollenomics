from __future__ import annotations

from collections.abc import Mapping
import csv
import json
from pathlib import Path
import tempfile
from typing import cast
import unittest

import pytest

from bijux_pollenomics.collection.exports.context_points import (
    write_context_points_csv,
    write_context_points_geojson,
)
from bijux_pollenomics.collection.sources.landclim.collection import (
    build_landclim_site_records,
    landclim_i_site_records,
)
from tests.support.geography import NORDIC_TEST_BBOX, SWEDEN_BOUNDARIES
from tests.support.workbooks import write_xlsx

CountryBoundaries = Mapping[str, Mapping[str, object]]


class LandClimSiteProjectionTests(unittest.TestCase):
    def test_duplicate_source_boundaries_refuse(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sites.xlsx"
            date_column = "No. of dates for model (*incl. top)"
            write_xlsx(
                path,
                {
                    "SiteData": [
                        [
                            "Country",
                            "Site",
                            "Archive",
                            "Lat",
                            "Lon",
                            "Elevation",
                            "Area",
                            "Basin",
                            date_column,
                            date_column,
                        ],
                        ["", "", "", "", "", "", "", "0-100 cal BP"],
                    ]
                },
            )
            with self.assertRaisesRegex(ValueError, "boundary is ambiguous"):
                landclim_i_site_records(
                    path, NORDIC_TEST_BBOX, cast(CountryBoundaries, SWEDEN_BOUNDARIES)
                )

    def test_source_boundary_detects_unlabeled_final_window(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sites.xlsx"
            write_xlsx(
                path,
                {
                    "SiteData": [
                        [
                            "Country",
                            "Site",
                            "Archive",
                            "Lat",
                            "Lon",
                            "Elevation",
                            "Area",
                            "Basin",
                            "",
                            "No. of dates for model (*incl. top)",
                        ],
                        ["", "", "", "", "", "", "", "0-100 cal BP"],
                        [
                            "SWE",
                            "Site",
                            "EPD",
                            "59.00.00N",
                            "17.00.00E",
                            "",
                            "",
                            "B",
                            "L",
                            "4",
                        ],
                    ]
                },
            )
            with self.assertRaisesRegex(ValueError, "unlabeled.*window"):
                landclim_i_site_records(
                    path, NORDIC_TEST_BBOX, cast(CountryBoundaries, SWEDEN_BOUNDARIES)
                )

    def test_window_markers_use_original_columns_and_reach_exports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "sites.xlsx"
            write_xlsx(
                path,
                {
                    "SiteData": [
                        [
                            "Country",
                            "Site",
                            "Archive",
                            "Lat",
                            "Lon",
                            "Elevation",
                            "Area",
                            "Basin",
                            "",
                            "",
                            "No. of dates for model (*incl. top)",
                        ],
                        [
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "0-100 cal BP",
                            "",
                            "350-700 cal BP",
                            "Date count",
                        ],
                        [
                            "SWE",
                            "Site",
                            "EPD",
                            "59.00.00N",
                            "17.00.00E",
                            "",
                            "",
                            "B",
                            "",
                            "L",
                            "4",
                        ],
                    ]
                },
            )
            records = landclim_i_site_records(
                path, NORDIC_TEST_BBOX, cast(CountryBoundaries, SWEDEN_BOUNDARIES)
            )
            self.assertEqual(
                dict(records[0].popup_rows)["Time windows"], "0-100 BP, 350-700 BP"
            )
            self.assertEqual(
                dict(records[0].popup_rows)["Basin type by time window"],
                "0-100 BP: B (Bog); 350-700 BP: L (Lake)",
            )
            self.assertEqual(
                (
                    records[0].time_start_bp,
                    records[0].time_end_bp,
                    records[0].record_count,
                ),
                (0, 700, 2),
            )
            csv_path, json_path = root / "sites.csv", root / "sites.geojson"
            write_context_points_csv(csv_path, records)
            write_context_points_geojson(json_path, records)
            with csv_path.open(newline="") as stream:
                exported = next(csv.DictReader(stream))
            self.assertEqual(
                (
                    exported["time_start_bp"],
                    exported["time_end_bp"],
                    exported["record_count"],
                ),
                ("0", "700", "2"),
            )
            feature = json.loads(json_path.read_text())["features"][0]["properties"]
            expected_popup = "0-100 BP: B (Bog); 350-700 BP: L (Lake)"
            csv_popup = dict(json.loads(exported["popup_rows_json"]))
            geo_popup = {item["label"]: item["value"] for item in feature["popup_rows"]}
            self.assertEqual(csv_popup["Basin type by time window"], expected_popup)
            self.assertEqual(geo_popup["Basin type by time window"], expected_popup)
            self.assertEqual(
                (
                    feature["time_start_bp"],
                    feature["time_end_bp"],
                    feature["record_count"],
                ),
                (0, 700, 2),
            )
            self.assertEqual(
                feature["temporal_semantics"], records[0].temporal_semantics
            )

    def test_populated_unlabeled_window_refuses(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sites.xlsx"
            write_xlsx(
                path,
                {
                    "SiteData": [
                        [
                            "Country",
                            "Site",
                            "Archive",
                            "Lat",
                            "Lon",
                            "Elevation",
                            "Area",
                            "Basin",
                        ],
                        [
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "0-100 cal BP",
                            "",
                            "350-700 cal BP",
                        ],
                        [
                            "SWE",
                            "Site",
                            "EPD",
                            "59.00.00N",
                            "17.00.00E",
                            "",
                            "",
                            "",
                            "B",
                            "",
                        ],
                    ]
                },
            )
            with self.assertRaisesRegex(ValueError, "unlabeled.*window"):
                landclim_i_site_records(
                    path, NORDIC_TEST_BBOX, cast(CountryBoundaries, SWEDEN_BOUNDARIES)
                )

    def test_duplicate_window_labels_refuse_ambiguous_columns(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sites.xlsx"
            write_xlsx(
                path,
                {
                    "SiteData": [
                        [
                            "Country",
                            "Site",
                            "Archive",
                            "Lat",
                            "Lon",
                            "Elevation",
                            "Area",
                            "Basin",
                        ],
                        [
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "0-100 cal BP",
                            "0-100 cal BP",
                            "350-700 cal BP",
                        ],
                        [
                            "SWE",
                            "Duplicate",
                            "EPD",
                            "59.00.00N",
                            "17.00.00E",
                            "",
                            "",
                            "B",
                            "L",
                        ],
                        [
                            "SWE",
                            "Missing",
                            "EPD",
                            "59.00.00N",
                            "17.00.00E",
                            "",
                            "",
                            "B",
                        ],
                    ]
                },
            )
            with self.assertRaisesRegex(
                ValueError, r"Duplicate LandClim I site window.*SiteData!2 column I"
            ):
                landclim_i_site_records(
                    path, NORDIC_TEST_BBOX, cast(CountryBoundaries, SWEDEN_BOUNDARIES)
                )

    def test_landclim_i_site_records_keep_basin_type_separate_from_time_windows(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "landclim_i.xlsx"
            write_xlsx(
                path,
                {
                    "SiteData": [
                        [
                            "Country",
                            "Site name",
                            "Database name\\Author\\LandClimI member collating the data",
                            "Lat (DMS)",
                            "Long (DMS)",
                            "Elevation (masl)",
                            "Area of site (ha) (*Actual size)",
                            "Basin type (ie. Lake or Bog)",
                            "",
                            "",
                            "",
                            "",
                            "No. of dates for model (*incl. top)",
                        ],
                        [
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "0-100 cal BP",
                            "100-350 cal BP",
                            "350-700 cal BP",
                            "2700-3200 cal BP",
                            "5700-6200 cal BP",
                        ],
                        [
                            "SWE",
                            "Lake One",
                            "EPD",
                            "59.00.00N",
                            "17.00.00E",
                            "15",
                            "20",
                            "L",
                            "",
                            "L",
                            "",
                            "",
                            "4*",
                        ],
                    ],
                },
            )

            records = landclim_i_site_records(
                path,
                NORDIC_TEST_BBOX,
                cast(CountryBoundaries, SWEDEN_BOUNDARIES),
            )

            self.assertEqual(len(records), 1)
            popup = dict(records[0].popup_rows)
            self.assertNotIn("Site type", popup)
            self.assertEqual(
                popup["Basin type by time window"],
                "0-100 BP: L (Lake); 100-350 BP: blank; "
                "350-700 BP: L (Lake); 2700-3200 BP: blank; 5700-6200 BP: blank",
            )
            self.assertEqual(popup["Time windows"], "0-100 BP, 350-700 BP")
            self.assertEqual(records[0].time_start_bp, 0)
            self.assertEqual(records[0].time_end_bp, 700)
            self.assertEqual(records[0].time_mean_bp, 350)
            self.assertEqual(records[0].time_label, "0-100 BP to 350-700 BP")
            self.assertEqual(
                cast(dict[str, object], records[0].temporal_semantics)[
                    "comparability_posture"
                ],
                "numeric_interval",
            )

    def test_build_landclim_site_records_reads_both_landclim_i_workbooks_and_uses_reported_country(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            raw_paths = {
                "marquer_2017_reveals_taxa_grid_cells.xlsx": tmp_path / "marquer.xlsx",
                "landclim_i_land_cover_types.xlsx": tmp_path
                / "landclim_i_land_cover_types.xlsx",
                "landclim_i_plant_functional_types.xlsx": tmp_path
                / "landclim_i_plant_functional_types.xlsx",
                "landclim_ii_site_metadata.xlsx": tmp_path / "landclim_ii.xlsx",
            }
            write_xlsx(
                raw_paths["marquer_2017_reveals_taxa_grid_cells.xlsx"],
                {
                    "Metadata": [
                        ["Grid", "Site", "", "Lat.", "Long.", "", "", "Basin type"]
                    ]
                },
            )
            landclim_i_rows: list[list[object]] = [
                [
                    "Country",
                    "Site name",
                    "Database name\\Author\\LandClimI member collating the data",
                    "Lat (DMS)",
                    "Long (DMS)",
                    "Elevation (masl)",
                    "Area of site (ha) (*Actual size)",
                    "Basin type (ie. Lake or Bog)",
                    "",
                ],
                ["", "", "", "", "", "", "", "0-100 cal BP"],
                [
                    "FIN",
                    "Fallback Site",
                    "EPD",
                    "60.00.00N",
                    "20.00.00E",
                    "10",
                    "2",
                    "L",
                    "L",
                ],
            ]
            write_xlsx(
                raw_paths["landclim_i_land_cover_types.xlsx"],
                {"SiteData": landclim_i_rows},
            )
            write_xlsx(
                raw_paths["landclim_i_plant_functional_types.xlsx"],
                {
                    "Site Data": [
                        *landclim_i_rows,
                        [
                            "FIN",
                            "PFT-only Site",
                            "EPD",
                            "60.10.00N",
                            "20.10.00E",
                            "14",
                            "4",
                            "B",
                            "",
                        ],
                    ]
                },
            )
            write_xlsx(
                raw_paths["landclim_ii_site_metadata.xlsx"],
                {
                    "LANDCLIMII metadata file": [
                        [
                            "SiteName",
                            "csvfilename",
                            "siteType",
                            "londd",
                            "latdd",
                            "Country",
                            "nTWs",
                        ],
                    ]
                },
            )

            records = build_landclim_site_records(
                raw_paths=raw_paths,
                bbox=NORDIC_TEST_BBOX,
                country_boundaries=cast(CountryBoundaries, SWEDEN_BOUNDARIES),
            )

            mirror, pft_only = records
            self.assertEqual(mirror.country, "Finland")
            self.assertEqual(mirror.name, "Fallback Site")
            self.assertEqual(mirror.time_start_bp, 0)
            self.assertEqual(mirror.time_end_bp, 100)
            assert mirror.source_record is not None
            self.assertEqual(
                [
                    (owner["sheet"], owner["row"])
                    for owner in mirror.source_record["landclim_workbook_rows"]
                ],
                [("SiteData", 3), ("Site Data", 3)],
            )
            self.assertEqual(pft_only.name, "PFT-only Site")
            assert pft_only.temporal_semantics is not None
            self.assertEqual(
                pft_only.temporal_semantics["provenance_locator"], "Site Data!4"
            )
            self.assertTrue(
                str(pft_only.temporal_semantics["provenance_path"]).endswith(
                    "plant_functional_types.xlsx"
                )
            )

            conflicting_row = [*landclim_i_rows[2]]
            conflicting_row[7] = "B"
            write_xlsx(
                raw_paths["landclim_i_plant_functional_types.xlsx"],
                {"Site Data": [*landclim_i_rows[:2], conflicting_row]},
            )
            with self.assertRaisesRegex(
                ValueError, "Conflicting LandClim sequence rows"
            ):
                build_landclim_site_records(
                    raw_paths,
                    NORDIC_TEST_BBOX,
                    cast(CountryBoundaries, SWEDEN_BOUNDARIES),
                )

    def test_landclim_ii_site_records_use_top_and_bottom_bp_as_interval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "landclim_ii.xlsx"
            write_xlsx(
                path,
                {
                    "LANDCLIMII metadata file": [
                        [
                            "SiteName",
                            "csvfilename",
                            "siteType",
                            "londd",
                            "latdd",
                            "Country",
                            "nTWs",
                            "TopBP",
                            "BotBP",
                        ],
                        [
                            "Lake Two",
                            "lake-two.csv",
                            "Lake",
                            "17.5",
                            "59.5",
                            "Sweden",
                            "4",
                            "150",
                            "2150",
                        ],
                    ]
                },
            )

            from bijux_pollenomics.collection.sources.landclim.collection import (
                landclim_ii_site_records,
            )

            records = landclim_ii_site_records(
                path, NORDIC_TEST_BBOX, cast(CountryBoundaries, SWEDEN_BOUNDARIES)
            )

            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].time_start_bp, 150)
            self.assertEqual(records[0].time_end_bp, 2150)
            self.assertEqual(records[0].time_mean_bp, 1150)
            self.assertEqual(records[0].time_label, "150-2150 BP")
            popup = dict(records[0].popup_rows)
            self.assertEqual(
                cast(dict[str, object], records[0].temporal_semantics)[
                    "evidence_class"
                ],
                "pollen_site_sequence_coverage",
            )
            self.assertNotIn("Data owner or collector", popup)

    def test_landclim_ii_refuses_negative_canonical_bp_and_keeps_source_bounds(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "landclim_ii.xlsx"
            write_xlsx(
                path,
                {
                    "LANDCLIMII metadata file": [
                        [
                            "SiteName",
                            "csvfilename",
                            "siteType",
                            "londd",
                            "latdd",
                            "Country",
                            "nTWs",
                            "TopBP",
                            "BotBP",
                        ],
                        [
                            "Modern Lake",
                            "modern-lake.csv",
                            "Lake",
                            "17.5",
                            "59.5",
                            "Sweden",
                            "4",
                            "-50",
                            "150",
                        ],
                    ]
                },
            )

            from bijux_pollenomics.collection.sources.landclim.collection import (
                landclim_ii_site_records,
            )

            [record] = landclim_ii_site_records(
                path, NORDIC_TEST_BBOX, cast(CountryBoundaries, SWEDEN_BOUNDARIES)
            )

            self.assertIsNone(record.time_start_bp)
            self.assertIsNone(record.time_end_bp)
            self.assertIsNone(record.time_mean_bp)
            self.assertEqual(dict(record.popup_rows)["Top BP"], "-50")
            semantics = cast(dict[str, object], record.temporal_semantics)
            self.assertEqual(semantics["comparability_posture"], "refused")
            self.assertEqual(semantics["refusal_reason_code"], "negative_bp")
            self.assertEqual(
                semantics["original_labels"], ["Top BP: -50", "Bottom BP: 150"]
            )


if __name__ == "__main__":
    unittest.main()


def test_landclim_ii_exact_source_bounds_remain_unrounded(tmp_path: Path) -> None:
    import json

    from bijux_pollenomics.collection.exports.context_points import (
        write_context_points_geojson,
    )
    from bijux_pollenomics.collection.sources.landclim.sites import (
        landclim_ii_site_records,
    )

    header = [
        "SiteName",
        "csvfilename",
        "londd",
        "latdd",
        "Country",
        "nTWs",
        "TopBP",
        "BotBP",
    ]
    cases = [
        ("-0.4", "10", "negative_bp", None),
        ("1.4", "10", "fractional_bp", None),
        ("10.4", "10.2", "reversed_interval", None),
        ("1e-999", "10", "fractional_bp", None),
        ("9007199254740990.9", "9007199254740991", "fractional_bp", None),
        ("9007199254740992", "9007199254740992", "unsafe_integer_bp", None),
        ("1e999999999999999999999", "10", "invalid_source_bp", None),
        ("0١e-999999999999999999999", "10", "invalid_source_bp", None),
        ("0１e-999999999999999999999", "10", "invalid_source_bp", None),
        ("NaN", "10", "non_finite", None),
        ("bad", "10", "invalid_source_bp", None),
        ("_10", "10", "invalid_source_bp", None),
        ("10_", "10", "invalid_source_bp", None),
        ("1__0", "10", "invalid_source_bp", None),
        ("1_.0", "10", "invalid_source_bp", None),
        ("1e_1", "10", "invalid_source_bp", None),
        ("", "10", "partial_interval", None),
        ("0.0", "10.0", "", (0, 10)),
        ("1_0", "10", "", (10, 10)),
        ("٠e-999999999999999999999", "10", "", (0, 10)),
        ("-0e999999999999999999999", "10", "", (0, 10)),
    ]
    for top, bottom, reason, expected in cases:
        row = ["Lake", "lake.csv", "17.5", "59.5", "Sweden", "1", top, bottom]
        source = tmp_path / "synthetic.xlsx"
        write_xlsx(source, {"LANDCLIMII metadata file": [header, row]})
        [record] = landclim_ii_site_records(source, NORDIC_TEST_BBOX, {})
        actual = (
            (record.time_start_bp, record.time_end_bp)
            if record.time_start_bp is not None
            else None
        )
        assert actual == expected
        semantics = cast(dict[str, object], record.temporal_semantics)
        assert semantics["refusal_reason_code"] == reason
        assert semantics["original_labels"] == ([f"Top BP: {top}"] if top else []) + [
            f"Bottom BP: {bottom}"
        ]
        destination = tmp_path / "point.geojson"
        write_context_points_geojson(destination, [record])
        properties = json.loads(destination.read_text())["features"][0]["properties"]
        assert properties["time_start_bp"] == record.time_start_bp
        assert properties["time_end_bp"] == record.time_end_bp
        assert properties["temporal_semantics"]["refusal_reason_code"] == reason


def test_landclim_i_basin_codes_remain_attached_to_source_windows(
    tmp_path: Path,
) -> None:
    import json

    from bijux_pollenomics.collection.exports.context_points import (
        write_context_points_geojson,
    )

    path = tmp_path / "site-metadata.xlsx"
    header = [
        "Country",
        "Site name",
        "Database",
        "Lat",
        "Lon",
        "Elevation",
        "Area",
        "Basin",
        "",
        "",
        "",
        "",
        "Dates",
    ]
    labels = [
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "0-100 cal BP",
        "100-350 cal BP",
        "350-700 cal BP",
        "2700-3200 cal BP",
        "5700-6200 cal BP",
    ]

    def row(name: str, codes: list[str]) -> list[str]:
        return ["SWE", name, "EPD", "59.00.00N", "17.00.00E", "", "", *codes, ""]

    write_xlsx(
        path,
        {
            "SiteData": [
                header,
                labels,
                row("Mixed", ["B", "B", "", "L", ""]),
                row("Missing", ["", "B", "L", "", ""]),
            ]
        },
    )
    records = {
        record.name: record
        for record in landclim_i_site_records(
            path, NORDIC_TEST_BBOX, cast(CountryBoundaries, SWEDEN_BOUNDARIES)
        )
    }
    mixed = dict(records["Mixed"].popup_rows)
    assert (
        mixed["Basin type by time window"]
        == "0-100 BP: B (Bog); 100-350 BP: B (Bog); 350-700 BP: blank; 2700-3200 BP: L (Lake); 5700-6200 BP: blank"
    )
    assert mixed["Time windows"] == "0-100 BP, 100-350 BP, 2700-3200 BP"
    missing = dict(records["Missing"].popup_rows)
    assert missing["Basin type by time window"].startswith(
        "0-100 BP: blank; 100-350 BP: B (Bog); 350-700 BP: L (Lake)"
    )
    assert all(
        "Site type" not in dict(record.popup_rows) for record in records.values()
    )
    destination = tmp_path / "points.geojson"
    write_context_points_geojson(destination, records.values())
    features = json.loads(destination.read_text())["features"]
    mapped = next(
        f["properties"] for f in features if f["properties"]["name"] == "Mixed"
    )
    assert {row["label"]: row["value"] for row in mapped["popup_rows"]}[
        "Basin type by time window"
    ] == mixed["Basin type by time window"]
    from bijux_pollenomics.reporting.map_document.temporal_admission import (
        feature_occurrence_intervals,
        feature_temporal_admission,
    )

    assert feature_temporal_admission(mapped) == ("contextual", None)
    assert feature_occurrence_intervals(mapped) == ()
    assert [
        (source["column"], source["source_label"])
        for source in mapped["source_record"]["landclim_marked_windows"]
    ] == [("H", "0-100 cal BP"), ("I", "100-350 cal BP"), ("K", "2700-3200 cal BP")]
    write_xlsx(
        path, {"SiteData": [header, labels, row("Invalid", ["L", "X", "", "", ""])]}
    )
    with pytest.raises(
        ValueError, match=r"Invalid LandClim I marked window.*SiteData!3 column I"
    ):
        landclim_i_site_records(path, NORDIC_TEST_BBOX, SWEDEN_BOUNDARIES)
