"""External context-layer projection coverage."""

from __future__ import annotations

from typing import cast
import unittest

import pytest

from bijux_pollenomics.reporting.context import (
    build_external_point_layer,
    build_external_polygon_layer,
)


class ExternalLayerTests(unittest.TestCase):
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

    def test_external_feature_preserves_declared_record_count_including_zero(
        self,
    ) -> None:
        layer = build_external_point_layer(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [18, 59]},
                        "properties": {
                            "layer_key": "zero-count",
                            "layer_label": "Zero-count source row",
                            "record_count": 0,
                        },
                    }
                ],
            }
        )

        feature = cast(list[dict[str, object]], layer["features"])[0]
        self.assertEqual(feature["record_count"], 0)

    def test_external_feature_refuses_malformed_declared_record_count(self) -> None:
        with pytest.raises(
            ValueError,
            match="feature record_count must be a nonnegative integer",
        ):
            build_external_point_layer(
                {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "geometry": {
                                "type": "Point",
                                "coordinates": [18, 59],
                            },
                            "properties": {
                                "layer_key": "bad-count",
                                "layer_label": "Malformed count",
                                "record_count": None,
                            },
                        }
                    ],
                }
            )

    def test_external_null_interval_preserves_valid_standalone_mean(self) -> None:
        layer = build_external_point_layer(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [18, 59]},
                        "properties": {
                            "layer_key": "mean-only",
                            "layer_label": "Mean-only chronology",
                            "temporal_semantics": {
                                "comparability_posture": "numeric_interval",
                                "evidence_class": "controlled_numeric_fixture",
                                "precision_posture": "controlled_source_interval",
                            },
                            "time_start_bp": None,
                            "time_end_bp": None,
                            "time_mean_bp": 123,
                        },
                    }
                ],
            }
        )

        feature = cast(list[dict[str, object]], layer["features"])[0]
        self.assertTrue(layer["applies_time_filter"])
        self.assertIsNone(feature["time_start_bp"])
        self.assertIsNone(feature["time_end_bp"])
        self.assertEqual(feature["time_mean_bp"], 123)

    def test_external_small_negative_and_nonfinite_bp_never_round_into_time(
        self,
    ) -> None:
        for value in (-0.4, "-0.4", float("inf"), "inf"):
            with self.subTest(value=value):
                layer = build_external_point_layer(
                    {
                        "type": "FeatureCollection",
                        "features": [
                            {
                                "type": "Feature",
                                "geometry": {
                                    "type": "Point",
                                    "coordinates": [18, 59],
                                },
                                "properties": {
                                    "layer_key": "invalid-mean",
                                    "layer_label": "Invalid mean",
                                    "time_mean_bp": value,
                                },
                            }
                        ],
                    }
                )

                feature = cast(list[dict[str, object]], layer["features"])[0]
                semantics = cast(dict[str, object], feature["temporal_semantics"])
                self.assertFalse(layer["applies_time_filter"])
                self.assertIsNone(feature["time_mean_bp"])
                self.assertEqual(semantics["comparability_posture"], "refused")
                self.assertIn(
                    semantics["refusal_reason_code"], {"negative_bp", "non_finite"}
                )

    def test_external_invalid_declared_mean_does_not_replace_it_with_midpoint(
        self,
    ) -> None:
        layer = build_external_point_layer(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [18, 59]},
                        "properties": {
                            "layer_key": "invalid-mean",
                            "layer_label": "Invalid mean",
                            "time_start_bp": 100,
                            "time_end_bp": 200,
                            "time_mean_bp": -0.4,
                            "temporal_semantics": {
                                "comparability_posture": "numeric_interval"
                            },
                        },
                    }
                ],
            }
        )

        feature = cast(list[dict[str, object]], layer["features"])[0]
        semantics = cast(dict[str, object], feature["temporal_semantics"])
        self.assertEqual(feature["time_start_bp"], 100)
        self.assertEqual(feature["time_end_bp"], 200)
        self.assertIsNone(feature["time_mean_bp"])
        notes = semantics["uncertainty_notes"]
        self.assertIsInstance(notes, list)
        assert isinstance(notes, list)
        self.assertIn("negative_bp", notes)

    def test_external_negative_bp_remains_context_without_numeric_admission(
        self,
    ) -> None:
        layer = build_external_point_layer(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {
                            "type": "Point",
                            "coordinates": [-70.7, -33.9],
                        },
                        "properties": {
                            "layer_key": "future-context",
                            "layer_label": "Future-dated source context",
                            "time_start_bp": -10,
                            "time_end_bp": 20,
                            "time_mean_bp": 5,
                            "time_label": "source interval -10 to 20 BP",
                            "temporal_semantics": {
                                "comparability_posture": "numeric_interval",
                                "time_start_bp": -10,
                                "time_end_bp": 20,
                                "time_mean_bp": 5,
                            },
                        },
                    }
                ],
            }
        )

        self.assertFalse(layer["applies_time_filter"])
        feature = cast(list[dict[str, object]], layer["features"])[0]
        self.assertEqual((feature["longitude"], feature["latitude"]), (-70.7, -33.9))
        self.assertIsNone(feature["time_start_bp"])
        self.assertIsNone(feature["time_end_bp"])
        self.assertIsNone(feature["time_mean_bp"])
        semantics = cast(dict[str, object], feature["temporal_semantics"])
        self.assertEqual(semantics["comparability_posture"], "refused")
        self.assertEqual(semantics["uncertainty_notes"], ["negative_bp"])

    def test_external_point_layers_enable_time_filter_with_declared_numeric_support(
        self,
    ) -> None:
        layer = build_external_point_layer(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [17.0, 59.0]},
                        "properties": {
                            "layer_key": "landclim-sites",
                            "layer_label": "LandClim pollen sites",
                            "country": "Sweden",
                            "name": "Lake One",
                            "category": "Pollen sequence",
                            "temporal_semantics": {
                                "comparability_posture": "numeric_interval",
                                "evidence_class": "controlled_numeric_fixture",
                                "precision_posture": "controlled_source_interval",
                            },
                            "time_start_bp": 0,
                            "time_end_bp": 700,
                        },
                    }
                ],
            }
        )

        self.assertTrue(layer["applies_time_filter"])
        self.assertTrue(layer["default_enabled"])
        layer_features = cast(list[dict[str, object]], layer["features"])
        self.assertEqual(layer_features[0]["time_start_bp"], 0)
        self.assertEqual(layer_features[0]["time_end_bp"], 700)
        self.assertEqual(layer_features[0]["time_mean_bp"], 350)
        self.assertEqual(layer_features[0]["time_label"], "0-700 BP")
        self.assertEqual(
            layer_features[0]["temporal_window_label"],
            "Recent and historical (0-1000 BP)",
        )

    def test_external_temporal_sead_fixture_is_time_filterable_with_declared_numeric_support(
        self,
    ) -> None:
        layer = build_external_point_layer(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [17.0, 59.0]},
                        "properties": {
                            "layer_key": "sead-temporal-evidence",
                            "layer_label": "SEAD temporal evidence",
                            "country": "Sweden",
                            "site_uuid": "site-uuid-1",
                            "name": "Dated chronology",
                            "category": "Environmental archaeology chronology",
                            "temporal_semantics": {
                                "comparability_posture": "numeric_interval",
                                "evidence_class": "controlled_numeric_fixture",
                                "precision_posture": "controlled_source_interval",
                            },
                            "time_start_bp": 1200,
                            "time_end_bp": 1800,
                        },
                    }
                ],
            }
        )

        self.assertTrue(layer["applies_time_filter"])
        self.assertTrue(layer["default_enabled"])
        layer_features = cast(list[dict[str, object]], layer["features"])
        self.assertEqual(layer_features[0]["time_start_bp"], 1200)
        self.assertEqual(layer_features[0]["time_end_bp"], 1800)
        self.assertEqual(layer_features[0]["site_uuid"], "site-uuid-1")

    def test_external_point_layers_do_not_treat_context_labels_as_numeric_time(
        self,
    ) -> None:
        layer = build_external_point_layer(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [17.0, 59.0]},
                        "properties": {
                            "layer_key": "sead-sites",
                            "layer_label": "SEAD environmental sites",
                            "country": "Sweden",
                            "name": "Undated site",
                            "category": "Environmental archive",
                            "time_label": "Relative chronology available",
                            "temporal_semantics": {
                                "comparability_posture": "context_only",
                                "temporal_window_key": "unresolved",
                                "temporal_window_label": "Unresolved",
                            },
                        },
                    }
                ],
            }
        )

        self.assertFalse(layer["applies_time_filter"])

    def test_external_site_inventory_stays_contextual_with_mixed_sead_chronology(
        self,
    ) -> None:
        layer = build_external_point_layer(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [17.0, 59.0]},
                        "properties": {
                            "layer_key": "sead-sites",
                            "layer_label": "SEAD environmental sites",
                            "country": "Sweden",
                            "name": "Dated site",
                            "category": "Environmental archive",
                            "time_start_bp": 1200,
                            "time_end_bp": 1800,
                        },
                    },
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [18.0, 60.0]},
                        "properties": {
                            "layer_key": "sead-sites",
                            "layer_label": "SEAD environmental sites",
                            "country": "Sweden",
                            "name": "Undated site",
                            "category": "Environmental archive",
                            "temporal_semantics": {
                                "comparability_posture": "unresolved",
                                "temporal_window_key": "unresolved",
                                "temporal_window_label": "Unresolved",
                            },
                        },
                    },
                ],
            }
        )

        self.assertFalse(layer["applies_time_filter"])
        self.assertFalse(layer["default_enabled"])

    def test_external_polygon_layers_enable_time_filter_with_declared_numeric_support(
        self,
    ) -> None:
        layer = build_external_polygon_layer(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {
                            "type": "Polygon",
                            "coordinates": [
                                [
                                    [16.0, 58.0],
                                    [17.0, 58.0],
                                    [17.0, 59.0],
                                    [16.0, 59.0],
                                    [16.0, 58.0],
                                ]
                            ],
                        },
                        "properties": {
                            "layer_key": "landclim-reveals-grid",
                            "layer_label": "LandClim REVEALS grid cells",
                            "country": "Sweden",
                            "temporal_semantics": {
                                "comparability_posture": "numeric_interval",
                                "evidence_class": "controlled_numeric_fixture",
                                "precision_posture": "controlled_source_interval",
                            },
                            "time_start_bp": 100,
                            "time_end_bp": 1200,
                        },
                    }
                ],
            }
        )

        self.assertTrue(layer["applies_time_filter"])


def _external_point(
    *,
    layer_key: object = "source-points",
    coordinates: list[object] | None = None,
    **properties: object,
) -> dict[str, object]:
    return {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": [0, 0] if coordinates is None else coordinates,
        },
        "properties": {
            "layer_key": layer_key,
            "layer_label": "Source points",
            **properties,
        },
    }


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("other_key", ["other-points", None])
def test_external_projection_checks_all_layer_owners(
    reverse: bool,
    other_key: str | None,
) -> None:
    points = [_external_point(), _external_point(layer_key=other_key)]
    if reverse:
        points.reverse()
    with pytest.raises(ValueError, match=r"layer identities|layer_key"):
        build_external_point_layer({"type": "FeatureCollection", "features": points})


@pytest.mark.parametrize(
    "coordinates", [[False, 0], [0, True], ["0", 0], [181, 0], [0, 91]]
)
def test_external_projection_refuses_non_geographic_coordinates(
    coordinates: list[object],
) -> None:
    with pytest.raises(ValueError, match=r"coordinates"):
        build_external_point_layer(
            {
                "type": "FeatureCollection",
                "features": [_external_point(coordinates=coordinates)],
            }
        )


@pytest.mark.parametrize("year", [0, 123])
def test_external_projection_preserves_declared_bp_point_alias(year: int) -> None:
    layer = build_external_point_layer(
        {
            "type": "FeatureCollection",
            "features": [
                _external_point(
                    time_year_bp=year,
                    temporal_semantics={"comparability_posture": "numeric_interval"},
                )
            ],
        }
    )
    feature = cast(list[dict[str, object]], layer["features"])[0]
    assert (feature["longitude"], feature["latitude"]) == (0, 0)
    assert feature["time_mean_bp"] == feature["time_year_bp"] == year
    assert layer["applies_time_filter"] is True


def test_external_projection_refuses_conflicting_bp_aliases() -> None:
    layer = build_external_point_layer(
        {
            "type": "FeatureCollection",
            "features": [
                _external_point(
                    time_year_bp=123,
                    time_mean_bp=124,
                    temporal_semantics={
                        "comparability_posture": "numeric_interval",
                    },
                )
            ],
        }
    )
    feature = cast(list[dict[str, object]], layer["features"])[0]
    semantics = cast(dict[str, object], feature["temporal_semantics"])
    assert semantics["refusal_reason_code"] == "conflicting_temporal_mean"
    assert layer["applies_time_filter"] is False
