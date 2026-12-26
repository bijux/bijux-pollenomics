"""Context labels retain inventory membership without supplying a receptor."""

from __future__ import annotations

import pytest

from bijux_pollenomics_dev.source_completion.depositional_context.roles import (
    checked_roles,
    context_role,
)


@pytest.mark.parametrize(
    ("literal", "category", "route"),
    [
        ("Raised Bog", "bog", "review_bog_model"),
        ("lake", "lake", "review_lake_model"),
        ("lake/bog", "mixed", "resolve_dated_regimes"),
        ("Drained Lake", "drained_lake", "resolve_dated_regimes"),
        ("Mire", "mire", "review_wetland_context"),
        ("Marsh", "marsh", "review_wetland_context"),
        ("Fen", "fen", "review_wetland_context"),
        (None, "unknown", "resolve_source_context"),
        ("Unknown", "unknown", "resolve_source_context"),
        ("bog beside lake", "unknown", "resolve_source_context"),
        ("coastal lagoon", "unknown", "resolve_source_context"),
    ],
)
def test_context_is_review_routing_without_timeless_model(
    literal: str | None, category: str, route: str
) -> None:
    row = context_role(
        partition="fixture",
        record_id="record",
        site_id="site",
        locator="source!2",
        literal=literal,
        country_status="assigned_sweden",
    )
    assert row.literal_context == literal
    assert row.context_class == category
    assert row.review_route == route
    assert row.inventory_role == "retain_without_model_filter"
    assert row.model_radius_m is None
    assert row.dated_regime_status == "not_established"
    assert row.model_footprint_status == "not_qualified"
    assert row.model_admission == "not_evaluated"
    assert row.physical_identity_status == "not_established"


def test_same_name_or_site_does_not_merge_partitions_or_claims() -> None:
    rows = [
        context_role(
            partition=source,
            record_id="same",
            site_id="same",
            locator="source!2",
            literal="lake",
            country_status="unresolved",
        )
        for source in ("neotoma", "landclim_ii")
    ]
    assert len(checked_roles(rows)) == 2
    with pytest.raises(ValueError, match="repeats"):
        checked_roles([rows[0], rows[0]])


def test_missing_record_identity_is_not_replaced_by_site_name() -> None:
    with pytest.raises(ValueError, match="identity"):
        context_role(
            partition="neotoma",
            record_id="",
            site_id="named site",
            locator="source!2",
            literal="lake",
            country_status="SE",
        )


def test_source_window_switch_is_not_collapsed_to_timeless_lake() -> None:
    rows = [
        context_role(
            partition="landclim_i",
            record_id="source!2",
            site_id="label",
            locator=f"source!{cell}2",
            literal=literal,
            country_status="SE",
            source_period=period,
            vocabulary="landclim_i_window",
        )
        for cell, literal, period in [
            ("H", "L", "100-350 BP"),
            ("I", "B", "350-700 BP"),
        ]
    ]
    assert [row.context_class for row in checked_roles(rows)] == ["lake", "bog"]
    assert [row.literal_context for row in rows] == ["L", "B"]
    assert all(row.dated_regime_status == "source_window_label_only" for row in rows)
    assert all(row.model_radius_m is None for row in rows)
    assert all(row.model_admission == "not_evaluated" for row in rows)
    with pytest.raises(ValueError, match="repeats"):
        checked_roles([rows[0], rows[0]])


def test_blank_or_unrecognized_window_symbols_do_not_become_lake() -> None:
    for literal in [None, "", "L/B", "X"]:
        row = context_role(
            partition="landclim_i",
            record_id="r",
            site_id="s",
            locator="source!H2",
            literal=literal,
            country_status="SE",
            source_period="source window",
            vocabulary="landclim_i_window",
        )
        assert row.literal_context == literal
        assert row.context_class == "unknown"
    with pytest.raises(ValueError, match="require"):
        context_role(
            partition="landclim_i",
            record_id="r",
            site_id="s",
            locator="source!H2",
            literal="L",
            country_status="SE",
            vocabulary="landclim_i_window",
        )


def test_context_symbol_does_not_leak_into_other_source_vocabulary() -> None:
    row = context_role(
        partition="neotoma",
        record_id="r",
        site_id="s",
        locator="source",
        literal="B",
        country_status="SE",
    )
    assert row.context_class == "unknown"
