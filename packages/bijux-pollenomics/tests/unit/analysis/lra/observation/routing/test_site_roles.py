import pytest

from bijux_pollenomics.analysis.lra.observation.routing.site_roles import (
    Decision,
    SiteWindow,
    route_sites,
)


def test_independent_roles_and_donor_exclusion() -> None:
    yes = Decision("eligible", "conditional evidence")
    no = Decision("denied", "no local basin support")
    unknown = Decision("unknown", "not qualified")
    regional = SiteWindow("large", "w", yes, no, yes, yes)
    target = SiteWindow("small", "w", no, yes, yes, yes)
    observed_only = SiteWindow("peat", "w", unknown, unknown, yes, yes)
    routes = route_sites((regional, target, observed_only))
    assert tuple(row.site_window for row in routes) == (regional, target, observed_only)
    assert routes[0].local_readiness == "denied"
    assert routes[1].local_readiness == "conditional"
    assert routes[1].candidate_donor_sites == ("large",)
    assert routes[2].local_readiness == "unknown"
    assert routes[2].site_window.observed == yes
    assert route_sites((target,))[0].local_readiness == "no_qualified_donor"


def test_refuses_duplicate_or_unexplained_decisions() -> None:
    yes = Decision("eligible", "documented")
    row = SiteWindow("site", "w", yes, yes, yes, yes)
    with pytest.raises(ValueError, match="duplicate"):
        route_sites((row, row))
    with pytest.raises(ValueError, match="reason"):
        route_sites((SiteWindow("site", "w", yes, yes, yes, Decision("unknown", "")),))


def test_iterator_roster_is_refused() -> None:
    with pytest.raises(ValueError):
        route_sites(iter(()))
