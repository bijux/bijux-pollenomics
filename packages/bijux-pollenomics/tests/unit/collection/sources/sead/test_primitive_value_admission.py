"""Keep SEAD values and source identifiers distinct from missingness."""

from __future__ import annotations

import math

import pytest

from bijux_pollenomics.collection.sources.sead.acquisition.access import (
    build_sead_site_access_model,
)
from bijux_pollenomics.collection.sources.sead.acquisition.identifiers import (
    optional_sead_identifier,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization.values import (
    parse_int_or_default,
    parse_optional_float,
)


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        float("nan"),
        float("inf"),
        -float("inf"),
        "NaN",
        "Infinity",
        "-Infinity",
        "not-a-number",
    ],
)
def test_optional_float_refuses_declared_invalid_values(value: object) -> None:
    with pytest.raises(ValueError, match="SEAD"):
        parse_optional_float(value)


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        float("nan"),
        float("inf"),
        -float("inf"),
        1.5,
        "NaN",
        "Infinity",
        "1.5",
        "not-a-number",
    ],
)
def test_integer_does_not_turn_invalid_values_into_zero(value: object) -> None:
    with pytest.raises(ValueError, match="SEAD"):
        parse_int_or_default(value)


def test_missing_and_valid_numeric_values_remain_distinct() -> None:
    assert parse_optional_float(None) is None
    assert parse_optional_float("") is None
    assert parse_int_or_default(None) == 0
    assert parse_int_or_default("", default=7) == 7
    assert parse_optional_float("1.25") == 1.25
    assert parse_optional_float(0) == 0.0
    assert parse_int_or_default("42") == 42
    assert parse_int_or_default(42.0) == 42
    assert math.isfinite(parse_optional_float("-123.5"))


def test_missing_site_id_and_optional_name_do_not_form_a_fake_url() -> None:
    model = build_sead_site_access_model({"site_id": None, "site_name": None})
    assert model["site_page_url"] == ""
    assert model["search_url"] == ""
    assert model["access_visibility"] == "no_stable_public_link"


@pytest.mark.parametrize("value", [True, False])
def test_boolean_source_identifiers_are_refused_before_lookup(value: object) -> None:
    with pytest.raises(ValueError, match="SEAD"):
        optional_sead_identifier(value)
    with pytest.raises(ValueError, match="SEAD"):
        build_sead_site_access_model({"site_id": value})


@pytest.mark.parametrize(
    "value", [True, False, float("nan"), float("inf"), "NaN", "-Infinity"]
)
@pytest.mark.parametrize("field", ["latitude_dd", "longitude_dd"])
def test_site_consumer_refuses_invalid_coordinates(field: str, value: object) -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.site_context import (
        normalize_sead_rows,
    )

    site: dict[str, object] = {
        "site_id": 23,
        "site_uuid": "uuid-23",
        "latitude_dd": 56.05,
        "longitude_dd": 14.28,
    }
    site[field] = value
    with pytest.raises(ValueError, match="Invalid SEAD numeric value"):
        normalize_sead_rows([site], {})


@pytest.mark.parametrize("value", [True, False])
def test_access_consumer_refuses_boolean_bibliography_id(value: bool) -> None:
    with pytest.raises(ValueError, match="Invalid SEAD source identifier"):
        build_sead_site_access_model(
            {
                "site_id": 23,
                "bibliography_rows": [
                    {"biblio_id": value, "url": "https://example.org"}
                ],
            }
        )


def test_relative_period_uses_present_alternate_method_name() -> None:
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.chronology_records import (
        _build_relative_period_row,
    )

    row = _build_relative_period_row(
        {"relative_date_id": 1},
        site_id=23,
        relative_age={},
        method={"name": None, "alternate_name": "Comparison"},
        uncertainty={},
        relation_identity={},
    )
    assert row["method_name"] == "Comparison"


def test_site_consumer_does_not_fabricate_missing_identity() -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.site_context import (
        normalize_sead_rows,
    )
    from tests.support.context_data import NordicBoundaryTestCase

    boundary = NordicBoundaryTestCase()
    boundary.setUp()
    [record] = normalize_sead_rows(
        [
            {
                "site_id": None,
                "site_name": None,
                "site_uuid": "uuid-23",
                "latitude_dd": 56.05,
                "longitude_dd": 14.28,
            }
        ],
        boundary.country_boundaries,
    )
    assert record.record_id == ""
    assert record.name == "SEAD site"
    assert record.source_url == ""


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("latitude_dd", 91),
        ("latitude_dd", -91),
        ("longitude_dd", 181),
        ("longitude_dd", -181),
    ],
)
def test_out_of_range_site_coordinates_are_not_published(
    field: str, value: int
) -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.site_context import (
        normalize_sead_rows,
    )
    from tests.support.context_data import NordicBoundaryTestCase

    boundary = NordicBoundaryTestCase()
    boundary.setUp()
    site: dict[str, object] = {
        "site_id": 23,
        "site_uuid": "uuid-23",
        "latitude_dd": 56.05,
        "longitude_dd": 14.28,
    }
    site[field] = value
    reason = (
        "latitude_out_of_range" if field == "latitude_dd" else "longitude_out_of_range"
    )
    with pytest.raises(ValueError, match=reason):
        normalize_sead_rows([site], boundary.country_boundaries)


@pytest.mark.parametrize(
    "invalid", [True, False, float("nan"), float("inf"), "NaN", "Infinity"]
)
def test_chronology_consumer_refuses_invalid_interval_endpoint(invalid: object) -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_claims import (
        normalize_sead_chronology_claims,
    )
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.temporal_evidence import (
        group_site_temporal_rows,
    )

    site = {
        "site_id": 23,
        "site_uuid": "uuid-23",
        "dating_range_rows": [
            {
                "analysis_dating_range_id": 34,
                "analysis_entity_id": 30,
                "age_type": "calibrated years BP",
                "time_start_bp": invalid,
                "time_end_bp": 800,
            }
        ],
    }
    [claim] = normalize_sead_chronology_claims(
        [site], provenance_record_id="synthetic", build_id="test"
    )
    assert claim["chronology_eligibility"] == "refused"
    assert group_site_temporal_rows(site) == []


@pytest.mark.parametrize("value", [True, False])
def test_dataset_id_is_refused_before_source_lookup(value: bool) -> None:
    from dataclasses import fields

    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.source_data.lookups import (
        build_lookup_index,
    )
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.source_data.source_tables import (
        SeadInventorySourceRows,
    )

    values = {field.name: [] for field in fields(SeadInventorySourceRows)}
    values["datasets"] = [{"dataset_id": value, "dataset_name": "example"}]
    with pytest.raises(ValueError, match="Invalid SEAD source identifier"):
        build_lookup_index(SeadInventorySourceRows(**values))


def test_temporal_consumer_preserves_missing_site_link() -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.temporal_evidence import (
        normalize_sead_temporal_evidence,
    )
    from tests.support.context_data import NordicBoundaryTestCase

    boundary = NordicBoundaryTestCase()
    boundary.setUp()
    site = {
        "site_id": None,
        "site_name": None,
        "site_uuid": "uuid-23",
        "latitude_dd": 56.05,
        "longitude_dd": 14.28,
        "dating_range_rows": [
            {
                "analysis_dating_range_id": 34,
                "analysis_entity_id": 30,
                "age_type": "calibrated years BP",
                "time_start_bp": 200,
                "time_end_bp": 800,
            }
        ],
    }
    [record] = normalize_sead_temporal_evidence([site], boundary.country_boundaries)
    assert record.source_url == ""
    assert record.name.startswith("SEAD site —")
    assert (record.time_start_bp, record.time_end_bp) == (200, 800)


@pytest.mark.parametrize("value", [True, False])
def test_temporal_consumer_refuses_boolean_site_id(value: bool) -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.temporal_evidence import (
        normalize_sead_temporal_evidence,
    )

    with pytest.raises(ValueError, match="Invalid SEAD source identifier"):
        normalize_sead_temporal_evidence([{"site_id": value}], {})


def test_temporal_consumer_preserves_numeric_site_id_representation() -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.temporal_evidence import (
        normalize_sead_temporal_evidence,
    )
    from tests.support.context_data import NordicBoundaryTestCase

    boundary = NordicBoundaryTestCase()
    boundary.setUp()
    site = {
        "site_id": "0023",
        "site_uuid": "uuid-23",
        "latitude_dd": 56.05,
        "longitude_dd": 14.28,
        "dating_range_rows": [
            {
                "analysis_dating_range_id": 34,
                "analysis_entity_id": 30,
                "age_type": "calibrated years BP",
                "time_start_bp": 200,
                "time_end_bp": 800,
            }
        ],
    }
    [record] = normalize_sead_temporal_evidence([site], boundary.country_boundaries)
    assert record.source_url.endswith("/site/0023")
    assert record.record_id.startswith("0023:")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("latitude_dd", 91),
        ("latitude_dd", -91),
        ("longitude_dd", 181),
        ("longitude_dd", -181),
    ],
)
def test_out_of_range_temporal_coordinates_are_not_published(
    field: str, value: int
) -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.temporal_evidence import (
        normalize_sead_temporal_evidence,
    )
    from tests.support.context_data import NordicBoundaryTestCase

    boundary = NordicBoundaryTestCase()
    boundary.setUp()
    site: dict[str, object] = {
        "site_id": 23,
        "site_uuid": "uuid-23",
        "latitude_dd": 56.05,
        "longitude_dd": 14.28,
    }
    site[field] = value
    reason = (
        "latitude_out_of_range" if field == "latitude_dd" else "longitude_out_of_range"
    )
    with pytest.raises(ValueError, match=reason):
        normalize_sead_temporal_evidence([site], boundary.country_boundaries)


def test_site_consumer_preserves_numeric_site_id_representation() -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.site_context import (
        normalize_sead_rows,
    )
    from tests.support.context_data import NordicBoundaryTestCase

    boundary = NordicBoundaryTestCase()
    boundary.setUp()
    [record] = normalize_sead_rows(
        [
            {
                "site_id": "0023",
                "site_uuid": "uuid-23",
                "latitude_dd": 56.05,
                "longitude_dd": 14.28,
            }
        ],
        boundary.country_boundaries,
    )
    assert record.record_id == "0023"
    assert record.source_url.endswith("/site/0023")


@pytest.mark.parametrize("coordinate", ["latitude_dd", "longitude_dd"])
@pytest.mark.parametrize("missing", [None, ""])
def test_missing_coordinate_is_preserved_as_absence(
    coordinate: str, missing: object
) -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.site_context import (
        normalize_sead_rows,
    )
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.temporal_evidence import (
        normalize_sead_temporal_evidence,
    )

    site: dict[str, object] = {
        "site_id": 23,
        "latitude_dd": 56.05,
        "longitude_dd": 14.28,
    }
    site[coordinate] = missing
    assert normalize_sead_rows([site], {}) == []
    assert normalize_sead_temporal_evidence([site], {}) == []


@pytest.mark.parametrize(
    ("latitude", "longitude", "reason"),
    [(None, 181, "longitude_out_of_range"), (91, None, "latitude_out_of_range")],
)
def test_missing_coordinate_does_not_hide_invalid_other_axis(
    latitude: int | None, longitude: int | None, reason: str
) -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.site_context import (
        normalize_sead_rows,
    )
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.temporal_evidence import (
        normalize_sead_temporal_evidence,
    )

    site = {"site_id": 23, "latitude_dd": latitude, "longitude_dd": longitude}
    for consumer in (normalize_sead_rows, normalize_sead_temporal_evidence):
        with pytest.raises(ValueError, match=reason):
            consumer([site], {})


@pytest.mark.parametrize(
    ("latitude", "longitude", "reason"),
    [
        (91, 14, "latitude_out_of_range"),
        (56, 181, "longitude_out_of_range"),
        (91, None, "latitude_out_of_range"),
        (None, 181, "longitude_out_of_range"),
    ],
)
def test_chronology_claim_refuses_invalid_geographic_axis(
    latitude: int | None, longitude: int | None, reason: str
) -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_claims import (
        normalize_sead_chronology_claims,
    )

    site = {
        "site_id": 23,
        "site_uuid": "uuid-23",
        "latitude_dd": latitude,
        "longitude_dd": longitude,
        "dating_range_rows": [
            {
                "analysis_dating_range_id": 34,
                "analysis_entity_id": 30,
                "age_type": "calibrated years BP",
                "time_start_bp": 200,
                "time_end_bp": 800,
            }
        ],
    }
    with pytest.raises(ValueError, match=reason):
        normalize_sead_chronology_claims(
            [site], provenance_record_id="synthetic", build_id="test"
        )


def test_chronology_claim_preserves_partial_coordinate() -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_claims import (
        normalize_sead_chronology_claims,
    )

    site = {
        "site_id": 23,
        "site_uuid": "uuid-23",
        "latitude_dd": None,
        "longitude_dd": 14,
        "dating_range_rows": [
            {
                "analysis_dating_range_id": 34,
                "analysis_entity_id": 30,
                "age_type": "calibrated years BP",
                "time_start_bp": 200,
                "time_end_bp": 800,
            }
        ],
    }
    [claim] = normalize_sead_chronology_claims(
        [site], provenance_record_id="synthetic", build_id="test"
    )
    assert claim["latitude_dd"] is None
    assert claim["longitude_dd"] == 14.0


@pytest.mark.parametrize("value", [True, False])
def test_citation_review_refuses_boolean_id_before_bibliography_lookup(
    value: bool,
) -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.review.service import (
        _citation_audit,
    )

    systems = [{"ecocode_system_id": 1, "name": "System", "biblio_id": value}]
    bibliography = [{"biblio_id": 1, "title": "Actual reference", "doi": None}]
    with pytest.raises(ValueError, match="Invalid SEAD source identifier"):
        _citation_audit(systems, bibliography)


def test_citation_review_preserves_valid_and_missing_authorities() -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.review.service import (
        _citation_audit,
    )

    systems = [
        {"ecocode_system_id": 1, "name": "One", "biblio_id": 1},
        {"ecocode_system_id": 2, "name": "Two", "biblio_id": None},
    ]
    bibliography = [
        {"biblio_id": 1, "title": "Actual reference", "doi": "10.1/example"}
    ]
    present, missing = _citation_audit(systems, bibliography)
    assert present["citation_title"] == "Actual reference"
    assert present["biblio_id"] == 1
    assert missing["citation_status"] == "missing"
    assert missing["citation_title"] is None


@pytest.mark.parametrize("value", [True, False])
def test_boolean_interval_is_not_counted_by_inventory_consumers(value: bool) -> None:
    from bijux_pollenomics.collection.sources.sead.collection.repository import (
        build_repository_inventory_summary,
    )
    from bijux_pollenomics.collection.sources.sead.review.inventory import (
        inventory_summary,
    )
    from bijux_pollenomics.collection.sources.sead.review.legibility import (
        duration_posture_for,
    )

    row = {"time_start_bp": value, "time_end_bp": 200}
    for consumer in (inventory_summary, build_repository_inventory_summary):
        assert consumer([row])["numeric_interval_row_count"] == 0
        assert (
            consumer([{"time_start_bp": 0, "time_end_bp": 200}])[
                "numeric_interval_row_count"
            ]
            == 1
        )
    assert duration_posture_for({}, row) == "duration_not_available"
    assert (
        duration_posture_for({}, {"time_start_bp": 0, "time_end_bp": 200})
        == "duration_span_visible"
    )


@pytest.mark.parametrize("value", [-1, -1.0, "-1"])
def test_site_consumer_refuses_negative_dataset_count(value: object) -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.normalization.site_context import (
        normalize_sead_rows,
    )
    from tests.support.context_data import NordicBoundaryTestCase

    boundary = NordicBoundaryTestCase()
    boundary.setUp()
    site = {
        "site_id": 23,
        "site_uuid": "uuid-23",
        "latitude_dd": 56.05,
        "longitude_dd": 14.28,
        "dataset_count": value,
    }
    with pytest.raises(ValueError, match="negative count"):
        normalize_sead_rows([site], boundary.country_boundaries)


@pytest.mark.parametrize(
    "doi",
    ["DOI: 10.1234/abc(de)", "10.1234/abc(de)", "https://doi.org/10.1234/abc%28de%29"],
)
def test_sead_doi_resolver_is_canonical_and_preserves_source_text(doi: str) -> None:
    row = {"site_id": 12, "bibliography_rows": [{"doi": doi}]}
    model = build_sead_site_access_model(row)
    assert model["reference_links"] == [
        {"label": doi, "url": "https://doi.org/10.1234/abc%28de%29"}
    ]
    assert row["bibliography_rows"] == [{"doi": doi}]


def test_sead_malformed_doi_does_not_create_a_reference_link() -> None:
    model = build_sead_site_access_model(
        {"site_id": 12, "bibliography_rows": [{"doi": "DOI: missing"}]}
    )
    assert model["reference_links"] == []
    assert model["access_visibility"] == "site_page_only"
