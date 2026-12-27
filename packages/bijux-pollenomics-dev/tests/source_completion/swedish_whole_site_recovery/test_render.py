"""Plots retain source scales and missingness without implying selected ages."""

from decimal import Decimal
import xml.etree.ElementTree as ET

from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.render import (
    age_depth_svg,
)


def _sample(
    depth: object, age: object, kind: str | None = "Varve years BP"
) -> dict[str, object]:
    return {
        "site_id": "neotoma:site:1",
        "sample_id": "neotoma:sample:1",
        "chronology_source_support": {"depth": {"present": True, "value": depth}},
        "source_age_claims": [{"source_age_value": age, "source_age_type": kind}],
    }


def test_source_zero_is_plotted_but_missing_age_is_not() -> None:
    site = {"site_id": "neotoma:site:1", "source_site_names": ["A & B"]}
    zero = age_depth_svg(site, [_sample(2, 0)])
    ET.fromstring(zero)
    assert b"<circle " in zero and b"Varve years BP" in zero
    assert b"A &amp; B" in zero and b"no chronology selected" in zero
    missing = age_depth_svg(site, [_sample(2, None, None)])
    ET.fromstring(missing)
    assert b"<circle " not in missing and b"Missing age is not zero" in missing


def test_mixed_age_scales_and_extreme_coordinates_are_safe() -> None:
    site = {"site_id": "neotoma:site:1", "source_site_names": []}
    mixed = age_depth_svg(
        site, [_sample(1, 50), _sample(2, 60, "Radiocarbon years BP")]
    )
    assert b"Multiple source age scales" in mixed and b"<circle " not in mixed
    extreme = age_depth_svg(site, [_sample(-1e308, -1e308), _sample(1e308, 1e308)])
    ET.fromstring(extreme)
    assert b"nan" not in extreme.lower() and b"inf" not in extreme.lower()
    underflow = age_depth_svg(site, [_sample(Decimal("1e-1000"), 10)])
    assert b"Unplottable support or claims: 1" in underflow


def test_mixed_depth_scope_shows_unassessed_support() -> None:
    from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.render import (
        index_html,
    )

    site = {
        "site_id": "neotoma:site:1",
        "source_site_names": ["Example"],
        "sample_count": 3,
        "source_label_match_count": None,
        "source_search": [],
        "source_search_withheld": False,
        "source_noted_depth_scope_counts": {
            "inside_source_noted_range": 1,
            "outside_source_noted_range": 1,
            "authorized_cm_depth_unavailable": 1,
        },
        "source_nonunique_reported_control_depths": {},
    }
    records = {
        "sites": [site],
        "screen_partition": {
            "candidates": [],
            "whole_site_exclusions": ["1", "2", "3"],
            "partial_site_exclusions": [],
        },
        "screen_summary": {
            "sites_before": 1,
            "samples_before": 3,
            "candidate_sites": 0,
            "whole_loss_sites": 1,
            "partial_loss_sites": 0,
        },
    }
    html = index_html(records)
    assert b"1 inside, 1 outside, 1 unassessed of 3 applicable samples" in html
    assert b"not an accepted chronology" in html
    assert b"zero levels have an approved calendar placement" in html
    assert b"This does not mean source evidence is unambiguous" in html


def test_all_unassessed_does_not_claim_a_verified_range() -> None:
    from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.render import (
        index_html,
    )

    site = {
        "site_id": "neotoma:site:1",
        "source_site_names": [],
        "sample_count": 2,
        "source_label_match_count": None,
        "source_search": [],
        "source_search_withheld": True,
        "source_noted_depth_scope_counts": {"source_note_unavailable_or_changed": 2},
        "source_nonunique_reported_control_depths": {},
    }
    records = {
        "sites": [site],
        "screen_partition": {
            "candidates": [],
            "whole_site_exclusions": ["1", "2"],
            "partial_site_exclusions": [],
        },
        "screen_summary": {
            "sites_before": 1,
            "samples_before": 2,
            "candidate_sites": 0,
            "whole_loss_sites": 1,
            "partial_loss_sites": 0,
        },
    }
    html = index_html(records)
    assert b"Source model range unavailable" in html
    assert b"2 unassessed of 2 applicable samples" in html
    assert b"Reviewed source model range;" not in html
