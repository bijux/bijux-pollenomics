"""Country decisions retain contradictory source evidence across consumers."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.neotoma.country.claims import country_claims
from bijux_pollenomics.collection.sources.neotoma.relational import (
    build_neotoma_relational_snapshot,
)
from bijux_pollenomics.collection.sources.neotoma.relational.reconciliation import (
    parent_country,
)
from tests.support.neotoma import country_decisions, download_row
from tests.support.neotoma.relational_shapes import mapping, rows


@pytest.mark.parametrize(
    ("values", "state", "recognized"),
    [
        ([], "absent", ()),
        ([{"country": "Atlantis"}], "unrecognized", ()),
        (["Sweden", "SWEDEN", "SE"], "unique", ("Sweden",)),
        (["Sweden", "Fixture county"], "unique", ("Sweden",)),
        (["Fixture county", "Sweden"], "unique", ("Sweden",)),
        (["Norway", "Finland"], "conflicting", ("Finland", "Norway")),
        (["Sweden", "Norway"], "conflicting", ("Norway", "Sweden")),
        ([{"country": "Sweden"}, {"country": "Atlantis"}], "unrecognized", ("Sweden",)),
    ],
)
def test_source_claims_preserve_distinct_states(values, state, recognized):
    claims = country_claims({"geopolitical": values})
    assert claims.state == state
    assert claims.recognized == recognized


@pytest.mark.parametrize(
    ("values", "comparison"),
    [
        ([], "not_supplied"),
        (["Norway", "Finland"], "conflicts"),
        (["Finland", "NORWAY", "Norway"], "conflicts"),
        (["Sweden", "Norway"], "unresolved"),
        (["Atlantis"], "unresolved"),
    ],
)
def test_nonunique_country_evidence_cannot_propagate(values, comparison):
    """Keep the producer and all relational owners on the same refusal."""
    row = download_row()
    mapping(row["site"])["geopolitical"] = values
    decisions = country_decisions([row])
    decision = decisions["20"]
    assert decision.decision_status == "review"
    assert decision.raw_country_comparison == comparison
    result = build_neotoma_relational_snapshot(
        [row],
        source_snapshot_id="sha256:fixture",
        build_id="fixture",
        country_by_site_id=decisions,
    )
    site = rows(result["sites"])[0]
    assert site["country_code"] == "UNASSIGNED"
    assert site["country_propagation_eligible"] is False
    assert site["source_geopolitical"] == values
    expected = country_claims({"geopolitical": values})
    assert site["source_country_claims"] == list(expected.recognized)
    assert site["source_country_claim_state"] == expected.state
    assert site["source_vs_derived_comparison"] == comparison
    for surface in ("collection_units", "datasets", "samples"):
        assert all(row["country_code"] == "UNASSIGNED" for row in rows(result[surface]))


def test_claim_order_and_duplicate_case_do_not_change_decision():
    left = download_row()
    right = deepcopy(left)
    mapping(left["site"])["geopolitical"] = ["SWEDEN", "SE", "sweden", "Fixture county"]
    mapping(right["site"])["geopolitical"] = [
        "Fixture county",
        "sweden",
        "SE",
        "SWEDEN",
    ]
    assert country_decisions([left])["20"] == country_decisions([right])["20"]
    assert country_decisions([left])["20"].decision_status == "assigned"


@pytest.mark.parametrize(
    "values", [[], ["Sweden", "Norway"], ["Norway", "Finland"], ["Atlantis"]]
)
def test_map_cannot_promote_country_claims_even_with_supplied_assigned_decision(values):
    from bijux_pollenomics.collection.sources.neotoma.context_points.projection import (
        normalize_neotoma_rows,
    )
    from bijux_pollenomics.collection.sources.neotoma.site_inventory.source_projection import (
        build_neotoma_site_row_from_download,
    )
    from tests.support.neotoma import country_boundaries

    trusted = download_row()
    assigned = country_decisions([trusted])
    row = deepcopy(trusted)
    mapping(row["site"])["geopolitical"] = values
    flat = build_neotoma_site_row_from_download(row)
    assert flat is not None
    assert (
        normalize_neotoma_rows(
            [flat], (0, 0, 5, 5), country_boundaries(), country_decisions=assigned
        )
        == []
    )


def test_conflicting_claims_remain_visible_when_geometry_is_missing():
    row = download_row()
    mapping(row["site"])["geopolitical"] = ["Sweden", "Norway"]
    mapping(row["site"]).pop("geography")
    decisions = country_decisions([row])
    decision = decisions["20"]
    assert decision.decision_status == "refused"
    assert decision.raw_country_comparison == "unresolved"
    result = build_neotoma_relational_snapshot(
        [row],
        source_snapshot_id="sha256:fixture",
        build_id="fixture",
        country_by_site_id=decisions,
    )
    site = rows(result["sites"])[0]
    assert site["source_country_claim_state"] == "conflicting"
    assert site["source_country_claims"] == ["Norway", "Sweden"]
    assert site["source_vs_derived_comparison"] == "unresolved"


def test_configured_country_alias_has_same_map_and_relational_posture():
    from bijux_pollenomics.collection.sources.neotoma.country.decisions import (
        build_neotoma_site_country_decisions,
    )
    from tests.support.neotoma import country_boundaries

    row = download_row()
    mapping(row["site"])["geopolitical"] = [{"country": "Sverige"}]
    decisions = build_neotoma_site_country_decisions(
        [row],
        country_boundaries(),
        boundary_artifact_digest="sha256:boundary",
        boundary_version="fixture",
        raw_country_aliases={"Sverige": "Sweden"},
    )
    assert decisions["20"].decision_status == "assigned"
    result = build_neotoma_relational_snapshot(
        [row],
        source_snapshot_id="sha256:fixture",
        build_id="fixture",
        country_by_site_id=decisions,
    )
    assert rows(result["sites"])[0]["country_propagation_eligible"] is True
    from bijux_pollenomics.collection.sources.neotoma.context_points.projection import (
        normalize_neotoma_rows,
    )
    from bijux_pollenomics.collection.sources.neotoma.site_inventory.source_projection import (
        build_neotoma_site_row_from_download,
    )

    flat = build_neotoma_site_row_from_download(row)
    assert flat is not None
    assert (
        len(
            normalize_neotoma_rows(
                [flat], (0, 0, 5, 5), country_boundaries(), country_decisions=decisions
            )
        )
        == 1
    )


def test_alias_cannot_override_an_existing_country_name():
    with pytest.raises(ValueError, match="alias conflicts"):
        country_claims({"geopolitical": ["Sweden"]}, aliases={"Sweden": "Norway"})


def test_explicit_unrecognized_country_is_not_discarded_beside_known_claim():
    row = download_row()
    mapping(row["site"])["geopolitical"] = [
        {"country": "Sweden"},
        {"country": "Atlantis"},
    ]
    decisions = country_decisions([row])
    assert decisions["20"].decision_status == "review"
    result = build_neotoma_relational_snapshot(
        [row],
        source_snapshot_id="sha256:fixture",
        build_id="fixture",
        country_by_site_id=decisions,
    )
    site = rows(result["sites"])[0]
    assert site["source_country_claims"] == ["Sweden"]
    assert site["source_country_claim_state"] == "unrecognized"
    assert site["country_code"] == "UNASSIGNED"


@pytest.mark.parametrize(
    "site",
    [
        {},
        {"site_id": "fixture"},
        {"site_id": "fixture", "country_code": None},
        {"site_id": "fixture", "country_code": "UNASSIGNED"},
    ],
)
def test_missing_and_null_parent_code_remain_unassigned(site):
    """Missing geography must not enter a synthetic country bin."""
    assert parent_country({"site_id": "fixture"}, [site]) == "UNASSIGNED"


@pytest.mark.parametrize("invalid", ["None", "", False, 1])
def test_invalid_parent_code_is_refused(invalid):
    """Values outside the normalized country vocabulary are malformed."""
    with pytest.raises(ValueError, match="Invalid country code"):
        parent_country(
            {"site_id": "fixture"},
            [{"site_id": "fixture", "country_code": invalid}],
        )


def test_assigned_parent_country_is_preserved():
    """A normalized parent assignment remains available to child summaries."""
    assert (
        parent_country(
            {"site_id": "fixture"}, [{"site_id": "fixture", "country_code": "SE"}]
        )
        == "SE"
    )
