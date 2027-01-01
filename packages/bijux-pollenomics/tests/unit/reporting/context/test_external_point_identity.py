"""Preserve absence and literal identity in external point features."""

from typing import cast
import unittest

from bijux_pollenomics.reporting.context import build_external_point_layer


class ExternalPointIdentityTests(unittest.TestCase):
    def test_null_and_missing_geography_and_identifiers_remain_absent(self) -> None:
        for properties in (
            {},
            {"country": None, "record_id": None, "source_url": None, "name": None},
        ):
            with self.subTest(properties=properties):
                layer = build_external_point_layer(
                    {
                        "type": "FeatureCollection",
                        "features": [
                            {
                                "type": "Feature",
                                "geometry": {"type": "Point", "coordinates": [18, 59]},
                                "properties": {
                                    "layer_key": "test",
                                    "layer_label": "Test",
                                    **properties,
                                },
                            }
                        ],
                    }
                )
                feature = cast(list[dict[str, object]], layer["features"])[0]
                self.assertFalse(layer["applies_country_filter"])
                for key in ("country", "evidence_row_id", "source_url", "title"):
                    self.assertEqual(feature[key], "")

    def test_literal_text_is_not_treated_as_json_null(self) -> None:
        layer = build_external_point_layer(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [18, 59]},
                        "properties": {
                            "layer_key": "test",
                            "layer_label": "Test",
                            "country": "None",
                            "record_id": "None",
                        },
                    }
                ],
            }
        )
        feature = cast(list[dict[str, object]], layer["features"])[0]
        self.assertTrue(layer["applies_country_filter"])
        self.assertEqual(feature["country"], "None")
        self.assertEqual(feature["evidence_row_id"], "None")
